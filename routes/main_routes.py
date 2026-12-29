from collections import Counter, defaultdict
from datetime import datetime
import math
import os
import sqlite3

from flask import Blueprint, render_template

from database.db_manager import get_db_connection
from modules.visualizer import generate_dashboard_charts

main_bp = Blueprint('main', __name__)
DB_PATH = os.path.join(os.path.dirname(__file__), '../database/smart_agri.db')


def _format_class_label(raw):
    """Return a clean human-readable crop/disease display label."""
    if raw is None:
        return 'Unknown'
    cleaned = ' '.join(str(raw).replace('___', ' ').replace('_', ' ').split())
    return cleaned.title() if cleaned else 'Unknown'


def _format_rule_status(raw):
    """Map internal fertilizer rule status codes to user-friendly labels."""
    if raw is None:
        return 'Unknown'
    text = str(raw).strip()
    if not text:
        return 'Unknown'
    mapping = {
        'APPROVED': 'Approved',
        'APPROVED_WITH_ADVISORY': 'Approved with Advisory',
        'REJECTED': 'Outside Safe Range',
    }
    upper = text.upper()
    if upper in mapping:
        return mapping[upper]
    return ' '.join(text.replace('_', ' ').split()).title()


def _normalize_confidence(raw):
    """Normalize confidence score to [0.0, 100.0] without mutating stored data."""
    if raw is None or isinstance(raw, bool):
        return (None, False)
    try:
        val = float(raw)
    except (ValueError, TypeError):
        return (None, False)
    if not math.isfinite(val):
        return (None, False)
    if 0.0 < val <= 1.0:
        return (min(100.0, val * 100.0), True)
    return (max(0.0, min(100.0, val)), False)


def _safe_float(raw):
    """Safely parse a finite float, returning None on invalid input."""
    if raw is None or isinstance(raw, bool):
        return None
    try:
        val = float(raw)
    except (ValueError, TypeError):
        return None
    return val if math.isfinite(val) else None


def _extract_crop_from_class(label):
    """Extract leading crop name from a formatted leaf label."""
    if not label or label == 'Unknown':
        return 'Crop'
    parts = str(label).split()
    return parts[0] if parts else 'Crop'


def _format_day_label(iso_date):
    """Format YYYY-MM-DD as cross-platform 'Dec 11' without %-d."""
    try:
        dt = datetime.strptime(iso_date, '%Y-%m-%d')
        return f"{dt.strftime('%b')} {dt.day}"
    except (ValueError, TypeError):
        return str(iso_date)


def _extract_valid_day(raw_ts):
    """Return YYYY-MM-DD if raw_ts starts with a valid calendar date, else None."""
    if not raw_ts:
        return None
    candidate = str(raw_ts).strip()[:10]
    if len(candidate) != 10:
        return None
    try:
        datetime.strptime(candidate, '%Y-%m-%d')
        return candidate
    except ValueError:
        return None


def _sorted_counts(counter_obj):
    """Sort Counter entries by count DESC, label ASC (case-insensitive)."""
    return sorted(counter_obj.items(), key=lambda item: (-item[1], str(item[0]).lower()))


def build_dashboard_analytics(conn):
    """Build read-only JSON-serializable analytics for the AgroSense dashboard."""
    cursor = conn.cursor()

    cursor.execute(
        'SELECT predicted_class, confidence, created_at '
        'FROM disease_predictions '
        'ORDER BY created_at DESC, prediction_id DESC'
    )
    disease_rows = cursor.fetchall()

    cursor.execute(
        'SELECT crop, soil_type, soil_ph, predicted_fertilizer, rule_status, created_at '
        'FROM fertilizer_records '
        'ORDER BY created_at DESC, record_id DESC'
    )
    fert_rows = cursor.fetchall()

    class_counts = Counter()
    class_labels = {}
    conf_values = []
    normalized_legacy_count = 0
    bucket_counts = {'low': 0, 'moderate': 0, 'high': 0}
    daily = defaultdict(lambda: {'disease': 0, 'fertilizer': 0})
    combined_recent = []

    for row in disease_rows:
        raw_class, raw_conf, raw_ts = row[0], row[1], row[2]
        class_key = str(raw_class).strip() if raw_class is not None and str(raw_class).strip() else 'Unknown'
        label = _format_class_label(class_key)
        class_counts[class_key] += 1
        class_labels[class_key] = label

        conf, was_normalized = _normalize_confidence(raw_conf)
        if was_normalized:
            normalized_legacy_count += 1

        if conf is not None:
            conf_values.append(conf)
            if conf < 60.0:
                bucket_counts['low'] += 1
                conf_status = 'Needs Review'
            elif conf < 80.0:
                bucket_counts['moderate'] += 1
                conf_status = 'Moderate'
            else:
                bucket_counts['high'] += 1
                conf_status = 'High'
            metric_str = f'{conf:.1f}%'
        else:
            conf_status = 'Unknown'
            metric_str = '—'

        ts_str = str(raw_ts).strip() if raw_ts is not None else ''
        day = _extract_valid_day(ts_str)
        if day:
            daily[day]['disease'] += 1

        combined_recent.append({
            'kind': 'disease',
            'label': label,
            'metric': metric_str,
            'crop': _extract_crop_from_class(label),
            'status': conf_status,
            'created_at': ts_str,
        })

    fert_counts = Counter()
    crop_counts = Counter()
    soil_counts = Counter()
    status_counts = {'APPROVED': 0, 'APPROVED_WITH_ADVISORY': 0, 'REJECTED': 0}
    ph_values = []
    ph_zones = {'acidic': 0, 'optimal': 0, 'alkaline': 0}

    for row in fert_rows:
        raw_crop, raw_soil, raw_ph, raw_fert, raw_status, raw_ts = (
            row[0],
            row[1],
            row[2],
            row[3],
            row[4],
            row[5],
        )
        crop_label = str(raw_crop).strip() if raw_crop is not None and str(raw_crop).strip() else 'Unknown'
        soil_label = str(raw_soil).strip() if raw_soil is not None and str(raw_soil).strip() else 'Unknown'
        fert_label = str(raw_fert).strip() if raw_fert is not None and str(raw_fert).strip() else 'Unknown'
        status_key = str(raw_status).strip().upper() if raw_status is not None else ''

        crop_counts[crop_label] += 1
        soil_counts[soil_label] += 1
        fert_counts[fert_label] += 1

        if status_key in status_counts:
            status_counts[status_key] += 1

        ph_val = _safe_float(raw_ph)
        if ph_val is not None:
            ph_values.append(ph_val)
            if ph_val < 5.5:
                ph_zones['acidic'] += 1
            elif ph_val > 8.0:
                ph_zones['alkaline'] += 1
            else:
                ph_zones['optimal'] += 1
            ph_metric = f'pH {ph_val:.1f}'
        else:
            ph_metric = '—'

        ts_str = str(raw_ts).strip() if raw_ts is not None else ''
        day = _extract_valid_day(ts_str)
        if day:
            daily[day]['fertilizer'] += 1

        combined_recent.append({
            'kind': 'fertilizer',
            'label': fert_label,
            'metric': ph_metric,
            'crop': crop_label,
            'status': _format_rule_status(raw_status),
            'created_at': ts_str,
        })

    disease_classes = [
        {'key': key, 'label': class_labels[key], 'count': cnt}
        for key, cnt in sorted(
            class_counts.items(),
            key=lambda item: (-item[1], class_labels[item[0]].lower()),
        )
    ]

    fertilizer_categories = [
        {'label': label, 'count': cnt}
        for label, cnt in _sorted_counts(fert_counts)
    ]
    crop_breakdown = [
        {'label': label, 'count': cnt}
        for label, cnt in _sorted_counts(crop_counts)
    ]
    soil_breakdown = [
        {'label': label, 'count': cnt}
        for label, cnt in _sorted_counts(soil_counts)
    ]

    if conf_values:
        conf_min = round(min(conf_values), 1)
        conf_avg = round(sum(conf_values) / len(conf_values), 1)
        conf_max = round(max(conf_values), 1)
    else:
        conf_min = 0.0
        conf_avg = 0.0
        conf_max = 0.0

    if ph_values:
        ph_min = round(min(ph_values), 1)
        ph_avg = round(sum(ph_values) / len(ph_values), 1)
        ph_max = round(max(ph_values), 1)
    else:
        ph_min = 0.0
        ph_avg = 0.0
        ph_max = 0.0

    activity_trend = [
        {
            'date': day,
            'label': _format_day_label(day),
            'disease': daily[day]['disease'],
            'fertilizer': daily[day]['fertilizer'],
            'total': daily[day]['disease'] + daily[day]['fertilizer'],
        }
        for day in sorted(daily.keys())
    ]

    combined_recent.sort(key=lambda item: item.get('created_at', ''), reverse=True)
    recent_activity = combined_recent[:5]

    disease_total = len(disease_rows)
    fert_total = len(fert_rows)

    return {
        'totals': {
            'disease': disease_total,
            'fertilizer': fert_total,
            'combined': disease_total + fert_total,
        },
        'highlights': {
            'top_disease': disease_classes[0]['label'] if disease_classes else None,
            'top_fertilizer': fertilizer_categories[0]['label'] if fertilizer_categories else None,
            'top_crop': crop_breakdown[0]['label'] if crop_breakdown else None,
        },
        'disease_classes': disease_classes,
        'confidence_stats': {
            'min': conf_min,
            'avg': conf_avg,
            'max': conf_max,
            'low_confidence_count': bucket_counts['low'],
            'normalized_legacy_count': normalized_legacy_count,
            'buckets': [
                {'key': 'low', 'label': 'Needs Review (<60%)', 'count': bucket_counts['low']},
                {'key': 'moderate', 'label': 'Moderate (60–79%)', 'count': bucket_counts['moderate']},
                {'key': 'high', 'label': 'High (≥80%)', 'count': bucket_counts['high']},
            ],
        },
        'fertilizer_categories': fertilizer_categories,
        'crop_breakdown': crop_breakdown,
        'soil_breakdown': soil_breakdown,
        'rule_statuses': [
            {'key': 'APPROVED', 'label': 'Approved', 'count': status_counts['APPROVED']},
            {'key': 'APPROVED_WITH_ADVISORY', 'label': 'Approved with Advisory', 'count': status_counts['APPROVED_WITH_ADVISORY']},
            {'key': 'REJECTED', 'label': 'Outside Safe Range', 'count': status_counts['REJECTED']},
        ],
        'soil_ph_stats': {
            'min': ph_min,
            'avg': ph_avg,
            'max': ph_max,
            'zones': [
                {'key': 'acidic', 'label': 'Acidic (<5.5)', 'count': ph_zones['acidic']},
                {'key': 'optimal', 'label': 'Optimal (5.5–8.0)', 'count': ph_zones['optimal']},
                {'key': 'alkaline', 'label': 'Alkaline (>8.0)', 'count': ph_zones['alkaline']},
            ],
        },
        'activity_trend': activity_trend,
        'recent_activity': recent_activity,
    }


@main_bp.route('/')
def home():
    return render_template('index.html')


@main_bp.route('/dashboard')
def dashboard():
    try:
        generate_dashboard_charts()
    except Exception:
        pass

    conn = get_db_connection()
    try:
        chart_data = build_dashboard_analytics(conn)
    finally:
        conn.close()

    disease_count = chart_data['totals']['disease']
    fert_count = chart_data['totals']['fertilizer']
    return render_template(
        'dashboard.html',
        disease_count=disease_count,
        fert_count=fert_count,
        chart_data=chart_data,
    )


@main_bp.route('/history')
def history():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM disease_predictions ORDER BY created_at DESC')
    disease_logs = cursor.fetchall()

    cursor.execute('SELECT * FROM fertilizer_records ORDER BY created_at DESC')
    fert_logs = cursor.fetchall()

    conn.close()
    return render_template('history.html', disease_logs=disease_logs, fert_logs=fert_logs)


@main_bp.route('/about')
def about():
    return render_template('about.html')
