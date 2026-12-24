from db_manager import get_db_connection, init_db


def seed_database():
  init_db()
  conn = get_db_connection()
  cursor = conn.cursor()

  # 1. Disease Information Seeding
  cursor.execute("""
    INSERT OR REPLACE INTO disease_information VALUES 
    ('Tomato_Early_blight', 'Tomato', 'Early Blight', 
     'Concentric dark spots on older leaves turning yellow.', 
     'Crop rotation, avoid overhead watering, remove infected leaves.', 
     'Educational screening tool only; consult local agronomist for confirmation.')
    """)

  # 2. Fertilizer Information Seeding
  cursor.execute("""
    INSERT OR REPLACE INTO fertilizer_information VALUES 
    ('DAP', 'High Nitrogen and Phosphorus (18-46-0)', 
     'Tomato, Potato, Wheat, Maize', 
     'Apply during early root establishment stages.', 
     'Avoid excessive use to prevent soil acidification.')
    """)

  # 3. Government Schemes Seeding
  schemes = [
      (
          "PM-KISAN",
          "Pradhan Mantri Kisan Samman Nidhi",
          "Direct Income Support",
          "Rs. 6,000/year in 3 DBT installments.",
          "Landholding farmer families.",
          "Register at pmkisan.gov.in or visit CSC.",
          "https://pmkisan.gov.in",
      ),
      (
          "PMFBY",
          "Pradhan Mantri Fasal Bima Yojana",
          "Crop Insurance",
          "Covers yield loss from drought, flood, pests.",
          "Farmers growing notified crops.",
          "Apply via bank or pmfby.gov.in.",
          "https://pmfby.gov.in",
      ),
      (
          "SHC",
          "Soil Health Card Scheme",
          "Soil Testing",
          "Free testing of 12 soil parameters.",
          "All farmers across India.",
          "Contact local KVK or soil lab.",
          "https://soilhealth.dac.gov.in",
      ),
  ]

  for s in schemes:
    cursor.execute(
        """
        INSERT OR REPLACE INTO gov_schemes (scheme_code, scheme_name, category, benefits, eligibility, how_to_apply, official_portal)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """,
        s,
    )

  conn.commit()
  conn.close()
  print("Database re-seeded with Gov Schemes successfully.")


if __name__ == "__main__":
  seed_database()