import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'smart_agri.db')


def get_db_connection():
  conn = sqlite3.connect(DB_PATH)
  conn.row_factory = sqlite3.Row
  return conn


def init_db():
  conn = get_db_connection()
  cursor = conn.cursor()

  cursor.execute("""
    CREATE TABLE IF NOT EXISTS disease_information (
        class_name TEXT PRIMARY KEY,
        crop_name TEXT NOT NULL,
        title TEXT NOT NULL,
        symptoms TEXT NOT NULL,
        preventive_care TEXT NOT NULL,
        disclaimer TEXT NOT NULL
    );""")

  cursor.execute("""
    CREATE TABLE IF NOT EXISTS fertilizer_information (
        fertilizer_name TEXT PRIMARY KEY,
        nutrient_profile TEXT NOT NULL,
        suitable_crops TEXT NOT NULL,
        usage_notes TEXT NOT NULL,
        sustainability_note TEXT NOT NULL
    );""")

  cursor.execute("""
    CREATE TABLE IF NOT EXISTS gov_schemes (
        scheme_id INTEGER PRIMARY KEY AUTOINCREMENT,
        scheme_code TEXT UNIQUE NOT NULL,
        scheme_name TEXT NOT NULL,
        category TEXT NOT NULL,
        benefits TEXT NOT NULL,
        eligibility TEXT NOT NULL,
        how_to_apply TEXT NOT NULL,
        official_portal TEXT NOT NULL
    );""")

  cursor.execute("""
    CREATE TABLE IF NOT EXISTS disease_predictions (
        prediction_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NULL,
        predicted_class TEXT NOT NULL,
        confidence REAL NOT NULL,
        image_name TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (predicted_class) REFERENCES disease_information(class_name)
    );""")

  cursor.execute("""
    CREATE TABLE IF NOT EXISTS fertilizer_records (
        record_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NULL,
        crop TEXT NOT NULL,
        soil_type TEXT NOT NULL,
        n REAL NOT NULL, p REAL NOT NULL, k REAL NOT NULL, soil_ph REAL NOT NULL,
        predicted_fertilizer TEXT NOT NULL,
        rule_status TEXT NOT NULL,
        explanation TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (predicted_fertilizer) REFERENCES fertilizer_information(fertilizer_name)
    );""")

  cursor.execute("""
    CREATE TABLE IF NOT EXISTS chat_logs (
        chat_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_message TEXT NOT NULL,
        bot_reply TEXT NOT NULL,
        matched_topic TEXT,
        engine_mode TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );""")

  conn.commit()
  conn.close()


def log_chat(user_message, bot_reply, matched_topic='General', engine_mode='Offline KB'):
  """Helper function imported by chatbot_routes.py to audit conversation turns."""
  try:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO chat_logs (user_message, bot_reply, matched_topic,'
        ' engine_mode) VALUES (?, ?, ?, ?)',
        (user_message, bot_reply, matched_topic, engine_mode),
    )
    conn.commit()
    conn.close()
  except Exception as e:
    print('Error logging chat interaction:', e)