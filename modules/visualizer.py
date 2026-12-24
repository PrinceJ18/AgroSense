import os
import matplotlib
import matplotlib.pyplot as plt
import sqlite3

matplotlib.use('Agg')
DB_PATH = os.path.join(os.path.dirname(__file__), '../database/smart_agri.db')

def generate_dashboard_charts():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Chart 1: Disease counts
    cursor.execute("SELECT predicted_class, COUNT(*) FROM disease_predictions GROUP BY predicted_class")
    disease_data = cursor.fetchall()
    
    # Chart 2: Fertilizer counts
    cursor.execute("SELECT predicted_fertilizer, COUNT(*) FROM fertilizer_records GROUP BY predicted_fertilizer")
    fert_data = cursor.fetchall()
    
    conn.close()
    
    os.makedirs('static/charts', exist_ok=True)
    
    # Plot Disease chart
    fig, ax = plt.subplots(figsize=(6, 4))
    if disease_data:
        labels = [row[0] for row in disease_data]
        counts = [row[1] for row in disease_data]
        ax.bar(labels, counts, color='#15803D')
        plt.xticks(rotation=45, ha='right')
    else:
        ax.text(0.5, 0.5, 'No Disease Logs Yet', ha='center', va='center')
    plt.tight_layout()
    plt.savefig('static/charts/disease_summary.png')
    plt.close()

    # Plot Fertilizer chart
    fig, ax = plt.subplots(figsize=(6, 4))
    if fert_data:
        labels = [row[0] for row in fert_data]
        counts = [row[1] for row in fert_data]
        ax.bar(labels, counts, color='#14532D')
        plt.xticks(rotation=45, ha='right')
    else:
        ax.text(0.5, 0.5, 'No Fertilizer Logs Yet', ha='center', va='center')
    plt.tight_layout()
    plt.savefig('static/charts/fertilizer_summary.png')
    plt.close()