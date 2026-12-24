import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class Config:
  SECRET_KEY = os.environ.get('SECRET_KEY', 'agri_smart_secret_key_2026')
  GEMINI_API_KEY = os.environ.get(
      'GEMINI_API_KEY',
      'ADD_YOUR_GEMINI_API_KEY_HERE'
  )
  MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB upload limit
  UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
  CHARTS_FOLDER = os.path.join(BASE_DIR, 'static', 'charts')
  DATABASE_PATH = os.path.join(BASE_DIR, 'database', 'smart_agri.db')

  DISEASE_MODEL_PATH = os.path.join(
      BASE_DIR, 'saved_models', 'mobilenetv2_plant.keras'
  )
  DISEASE_CLASSES_PATH = os.path.join(
      BASE_DIR, 'saved_models', 'disease_class_names.json'
  )
  FERTILIZER_MODEL_PATH = os.path.join(
      BASE_DIR, 'saved_models', 'rf_fertilizer_model.pkl'
  )
  FERTILIZER_ENCODERS_PATH = os.path.join(
      BASE_DIR, 'saved_models', 'fertilizer_encoders.pkl'
  )