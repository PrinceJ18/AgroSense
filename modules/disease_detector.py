import json
import numpy as np
from PIL import Image
import tensorflow as tf

LOW_CONFIDENCE = 0.60


def load_disease_model(model_path, classes_path):
  model = tf.keras.models.load_model(model_path)
  with open(classes_path, 'r', encoding='utf-8') as f:
    data = json.load(f)
    class_names = (
        data['classes'] if isinstance(data, dict) and 'classes' in data else data
    )
  return model, class_names


def is_valid_image(file_stream_or_path):
  try:
    with Image.open(file_stream_or_path) as im:
      im.verify()
    if hasattr(file_stream_or_path, 'seek'):
      file_stream_or_path.seek(0)
    return True
  except Exception:
    return False


def _prepare_tensor(pil_img):
  if pil_img.mode != 'RGB':
    pil_img = pil_img.convert('RGB')
  pil_img = pil_img.resize((224, 224), Image.Resampling.BILINEAR)
  img_array = np.array(pil_img, dtype=np.float32)
  img_batch = np.expand_dims(img_array, axis=0)
  return tf.keras.applications.mobilenet_v2.preprocess_input(img_batch)


def predict_leaf_pil(pil_img, model, class_names):
  """In-memory inference helper for live camera frames."""
  tensor = _prepare_tensor(pil_img)
  probs = model.predict(tensor, verbose=0)[0]
  top_idx = int(np.argmax(probs))
  confidence = float(probs[top_idx])
  label = (
      class_names[str(top_idx)]
      if isinstance(class_names, dict)
      else class_names[top_idx]
  )
  return {
      'class_name': label,
      'confidence': round(confidence * 100, 2),
      'low_confidence': bool(confidence < LOW_CONFIDENCE),
  }


def predict_leaf_disease(image_path, model, class_names):
  """Disk-backed inference function for uploaded files."""
  with Image.open(image_path) as img:
    return predict_leaf_pil(img, model, class_names)