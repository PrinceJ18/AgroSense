import os
import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


def train_fertilizer_model():
  csv_path = os.path.join('datasets', 'fertilizer_prediction.csv')

  if not os.path.exists(csv_path):
    print(
        f'Error: CSV file missing at {csv_path}. Please place your dataset'
        ' there.'
    )
    return

  df = pd.read_csv(csv_path)
  df.columns = df.columns.str.strip()

  X = df[['Crop Type', 'Soil Type', 'Nitrogen', 'Phosphorous', 'Potassium']]
  y = df['Fertilizer Name']

  X_train, X_test, y_train, y_test = train_test_split(
      X, y, test_size=0.20, random_state=42, stratify=y
  )

  categorical_features = ['Crop Type', 'Soil Type']
  preprocessor = ColumnTransformer(
      transformers=[(
          'cat',
          OneHotEncoder(handle_unknown='ignore'),
          categorical_features,
      )],
      remainder='passthrough',
  )

  pipeline = Pipeline(
      steps=[
          ('preprocessor', preprocessor),
          (
              'classifier',
              RandomForestClassifier(n_estimators=150, random_state=42),
          ),
      ]
  )

  pipeline.fit(X_train, y_train)

  output_dir = 'saved_models'
  os.makedirs(output_dir, exist_ok=True)

  model_path = os.path.join(output_dir, 'rf_fertilizer_model.pkl')
  encoders_path = os.path.join(output_dir, 'fertilizer_encoders.pkl')

  joblib.dump(pipeline, model_path)

  encoder_metadata = {
      'supported_crops': sorted(list(df['Crop Type'].unique())),
      'supported_soils': sorted(list(df['Soil Type'].unique())),
  }
  joblib.dump(encoder_metadata, encoders_path)

  print('=== Model 2 Local Training Complete ===')
  print(f'Saved local pipeline: {model_path}')
  print(f'Saved encoder metadata: {encoders_path}')


if __name__ == '__main__':
  train_fertilizer_model()