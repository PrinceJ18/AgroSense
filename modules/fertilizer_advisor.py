import pandas as pd

def predict_fertilizer(model, crop, soil_type, n, p, k):
    # Column keys match training dataset schema
    row = pd.DataFrame([{
        "Crop Type": crop,
        "Soil Type": soil_type,
        "Nitrogen": n,
        "Phosphorous": p,
        "Potassium": k
    }])
    return model.predict(row)[0]