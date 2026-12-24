from flask import Blueprint, render_template
import sqlite3
import os
from modules.visualizer import generate_dashboard_charts

main_bp = Blueprint('main', __name__)
DB_PATH = os.path.join(os.path.dirname(__file__), '../database/smart_agri.db')

@main_bp.route('/')
def home():
    return render_template('index.html')

@main_bp.route('/dashboard')
def dashboard():
    generate_dashboard_charts()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM disease_predictions")
    disease_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM fertilizer_records")
    fert_count = cursor.fetchone()[0]
    
    conn.close()
    return render_template('dashboard.html', disease_count=disease_count, fert_count=fert_count)

@main_bp.route('/history')
def history():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM disease_predictions ORDER BY created_at DESC")
    disease_logs = cursor.fetchall()
    
    cursor.execute("SELECT * FROM fertilizer_records ORDER BY created_at DESC")
    fert_logs = cursor.fetchall()
    
    conn.close()
    return render_template('history.html', disease_logs=disease_logs, fert_logs=fert_logs)

@main_bp.route('/about')
def about():
    return render_template('about.html')