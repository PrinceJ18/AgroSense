import io
import os
import sqlite3
import uuid
from datetime import datetime
from flask import Blueprint, current_app, jsonify, render_template, request
from database.db_manager import get_db_connection
from modules.disease_detector import (
    is_valid_image,
    predict_leaf_disease,
    predict_leaf_pil,
)
from PIL import Image

disease_bp = Blueprint('disease', __name__)
DB_PATH = os.path.join(os.path.dirname(__file__), '../database/smart_agri.db')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}


def allowed_file(filename):
  return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@disease_bp.route('/detect-disease', methods=['GET', 'POST'])
def detect_disease():
  if request.method == 'GET':
    return render_template('detect_disease.html')

  file = request.files.get('leaf_image')
  if not file or file.filename == '':
    return render_template('detect_disease.html', error='No image selected.')

  if not allowed_file(file.filename) or not is_valid_image(file.stream):
    return render_template(
        'detect_disease.html', error='Invalid image file. Please upload JPG or PNG.'
    )

  ext = file.filename.rsplit('.', 1)[1].lower()
  unique_name = f'upload_{datetime.now().strftime("%Y%m%d_%H%M%S")}_{uuid.uuid4().hex[:8]}.{ext}'
  filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], unique_name)
  file.save(filepath)

  # Fetch models from app instance or global variables safely
  disease_model = getattr(current_app, 'disease_model', None)
  disease_classes = getattr(current_app, 'disease_classes', None)

  if disease_model is None or disease_classes is None:
    from app import disease_classes, disease_model

  if disease_model is None:
    return render_template(
        'detect_disease.html', error='Disease model not loaded on server.'
    )

  result = predict_leaf_disease(filepath, disease_model, disease_classes)

  conn = sqlite3.connect(DB_PATH)
  conn.row_factory = sqlite3.Row
  cursor = conn.cursor()
  cursor.execute(
      'SELECT * FROM disease_information WHERE class_name = ?',
      (result['class_name'],),
  )
  kb_data = cursor.fetchone()

  cursor.execute(
      'INSERT INTO disease_predictions (predicted_class, confidence,'
      ' image_name) VALUES (?, ?, ?)',
      (result['class_name'], result['confidence'], unique_name),
  )
  conn.commit()
  conn.close()

  return render_template(
      'result.html',
      type='disease',
      result=result,
      kb=kb_data,
      image_url=f'/static/uploads/{unique_name}',
  )


@disease_bp.route('/api/scan-leaf-frame', methods=['POST'])
def scan_leaf_frame():
  if 'frame' not in request.files:
    return jsonify({'error': 'No frame provided'}), 400
  try:
    file = request.files['frame']
    img = Image.open(io.BytesIO(file.read()))

    disease_model = getattr(current_app, 'disease_model', None)
    disease_classes = getattr(current_app, 'disease_classes', None)

    if disease_model is None or disease_classes is None:
      from app import disease_classes, disease_model

    if disease_model is None:
      return jsonify({
          'class_name': 'Model Loading...',
          'confidence': 0.0,
          'low_confidence': True,
      })
    res = predict_leaf_pil(img, disease_model, disease_classes)
    return jsonify(res)
  except Exception as e:
    return jsonify({'error': str(e)}), 500