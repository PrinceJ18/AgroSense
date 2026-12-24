import os
import joblib
from flask import Flask, flash, render_template

from config import Config
from database.db_manager import init_db
from modules.disease_detector import load_disease_model

# Import Blueprints
from routes.chatbot_routes import chatbot_bp
from routes.disease_routes import disease_bp
from routes.fertilizer_routes import fertilizer_bp
from routes.main_routes import main_bp

app = Flask(__name__)
app.config.from_object(Config)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['CHARTS_FOLDER'], exist_ok=True)

# Initialize Database Schema
init_db()

# Pre-load Models
disease_model = None
disease_classes = None
fert_model = None

if os.path.exists(app.config['DISEASE_MODEL_PATH']) and os.path.exists(
    app.config['DISEASE_CLASSES_PATH']
):
  disease_model, disease_classes = load_disease_model(
      app.config['DISEASE_MODEL_PATH'], app.config['DISEASE_CLASSES_PATH']
  )

if os.path.exists(app.config['FERTILIZER_MODEL_PATH']):
  fert_model = joblib.load(app.config['FERTILIZER_MODEL_PATH'])

# Load Chatbot Engine
try:
  from modules.chatbot_engine import AgroSenseChatbot

  app.chatbot = AgroSenseChatbot(app.config['DATABASE_PATH'])
except Exception as e:
  print('Chatbot Engine Status:', e)
  app.chatbot = None

# Register All Blueprints
app.register_blueprint(main_bp)
app.register_blueprint(disease_bp)
app.register_blueprint(fertilizer_bp)
app.register_blueprint(chatbot_bp)


@app.errorhandler(413)
def request_entity_too_large(error):
  flash('Selected file exceeds the 5 MB limit.', 'danger')
  return render_template('detect_disease.html', error='File exceeds limit.'), 413


if __name__ == '__main__':
  app.run(host='127.0.0.1', port=5000, debug=True)