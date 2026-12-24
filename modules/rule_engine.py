def check_inputs(values, limits):
  errors = []
  for name, v in values.items():
    lo, hi = limits[name]
    if v is None or not (lo <= v <= hi):
      errors.append(f'{name} value must be bounded between {lo} and {hi}.')
  return errors


def validate_fertilizer_recommendation(crop, soil_ph, predicted_fert, kb_entry):
  if not (3.5 <= soil_ph <= 9.5):
    return {
        'status': 'REJECTED',
        'flags': [
            'Soil pH lies outside realistic agricultural limits (3.5 - 9.5).'
        ],
    }

  flags = []
  if kb_entry and crop.lower() not in kb_entry['suitable_crops'].lower():
    flags.append(
        f'Agronomic Warning: Verify if {predicted_fert} is optimal for {crop}.'
    )
  if soil_ph < 5.5 or soil_ph > 8.0:
    flags.append('Extreme Soil pH Detected: Professional soil testing advised.')

  status = 'APPROVED_WITH_ADVISORY' if flags else 'APPROVED'
  return {'status': status, 'flags': flags}