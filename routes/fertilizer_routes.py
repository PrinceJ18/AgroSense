import os
import sqlite3
from flask import Blueprint, render_template, request
from modules.fertilizer_advisor import predict_fertilizer
from modules.rule_engine import check_inputs, validate_fertilizer_recommendation

fertilizer_bp = Blueprint('fertilizer', __name__)
DB_PATH = os.path.join(os.path.dirname(__file__), '../database/smart_agri.db')

INPUT_LIMITS = {
    'N': (0, 140),
    'P': (0, 145),
    'K': (0, 205),
    'soil_ph': (3.5, 9.5)
}

@fertilizer_bp.route('/recommend-fertilizer', methods=['GET', 'POST'])
def recommend_fertilizer():
    if request.method == 'POST':
        try:
            crop = request.form.get('crop')
            soil_type = request.form.get('soil_type')
            n = float(request.form.get('n'))
            p = float(request.form.get('p'))
            k = float(request.form.get('k'))
            soil_ph = float(request.form.get('soil_ph'))
        except (ValueError, TypeError):
            return render_template('recommend_fertilizer.html', error="Invalid numeric values entered.")
            
        input_errors = check_inputs({'N': n, 'P': p, 'K': k, 'soil_ph': soil_ph}, INPUT_LIMITS)
        if input_errors:
            return render_template('recommend_fertilizer.html', error="; ".join(input_errors))

        from app import fert_model
        if fert_model is None:
            return render_template('recommend_fertilizer.html', error="Fertilizer model not loaded. Run local training first.")
            
        pred_fert = predict_fertilizer(fert_model, crop, soil_type, n, p, k)
        
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM fertilizer_information WHERE fertilizer_name = ?", (pred_fert,))
        kb_data = cursor.fetchone()
        
        validation = validate_fertilizer_recommendation(crop, soil_ph, pred_fert, kb_data)
        
        explanation = "; ".join(validation['flags']) if validation['flags'] else "Optimal nutrient alignment."
        
        cursor.execute(
            """INSERT INTO fertilizer_records 
               (crop, soil_type, n, p, k, soil_ph, predicted_fertilizer, rule_status, explanation) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (crop, soil_type, n, p, k, soil_ph, pred_fert, validation['status'], explanation)
        )
        conn.commit()
        conn.close()
        
        return render_template('result.html', type='fertilizer', crop=crop, soil=soil_type, n=n, p=p, k=k, ph=soil_ph, pred_fert=pred_fert, validation=validation, kb=kb_data)

    return render_template('recommend_fertilizer.html')