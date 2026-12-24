import sqlite3
from datetime import date, datetime

from database.db_manager import DATABASE_PATH


def get_latest_prices(
    commodity,
    state="Madhya Pradesh",
    district=None,
    mandi=None,
    limit=20
):
    """
    Fetch only verified market prices.
    Never generates or estimates missing prices.
    """

    commodity = (commodity or "").strip()

    if not commodity:
        return {
            "status": "invalid",
            "message": "Please specify a commodity.",
            "records": []
        }

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row

    try:
        cursor = conn.cursor()

        # Farmer-facing results must pass both verification checks.
        conditions = [
            "LOWER(commodity) LIKE LOWER(?)",
            "unit_verified = 1",
            "LOWER(provenance_status) = 'verified'"
        ]
        params = [f"%{commodity}%"]

        if state:
            conditions.append("LOWER(state) LIKE LOWER(?)")
            params.append(f"%{state.strip()}%")

        if district:
            conditions.append("LOWER(district) LIKE LOWER(?)")
            params.append(f"%{district.strip()}%")

        if mandi:
            conditions.append("LOWER(mandi_name) LIKE LOWER(?)")
            params.append(f"%{mandi.strip()}%")

        where_clause = " AND ".join(conditions)

        latest = cursor.execute(
            f"""
            SELECT MAX(arrival_date)
            FROM market_prices
            WHERE {where_clause}
            """,
            params
        ).fetchone()[0]

        if not latest:
            return {
                "status": "no_data",
                "message": (
                    f"No verified market price found for {commodity}"
                    + (f" in {state}" if state else "")
                    + ". Unverified records are not displayed."
                ),
                "records": []
            }

        rows = cursor.execute(
            f"""
            SELECT
                commodity,
                state,
                district,
                mandi_name,
                arrival_date,
                min_price,
                max_price,
                modal_price,
                unit,
                source_url,
                source_name,
                fetched_at,
                variety,
                grade,
                unit_verified,
                provenance_status
            FROM market_prices
            WHERE {where_clause}
              AND arrival_date = ?
            ORDER BY modal_price DESC
            LIMIT ?
            """,
            params + [latest, max(1, min(int(limit), 100))]
        ).fetchall()

    finally:
        conn.close()

    records = [dict(row) for row in rows]

    try:
        latest_date = datetime.strptime(
            latest, "%Y-%m-%d"
        ).date()
        age_days = (date.today() - latest_date).days
    except (ValueError, TypeError):
        age_days = None

    if age_days is None:
        freshness = "unknown"
        warning = "The arrival date could not be validated."
    elif age_days < 0:
        freshness = "unknown"
        warning = "The arrival date is in the future."
    elif age_days <= 2:
        freshness = "recent"
        warning = None
    elif age_days <= 7:
        freshness = "aging"
        warning = "Prices may be outdated. Check the arrival date."
    else:
        freshness = "stale"
        warning = (
            "OLD DATA: Do not treat these as today's market prices."
        )

    return {
        "status": "success",
        "commodity": commodity,
        "state": state,
        "latest_arrival_date": latest,
        "data_age_days": age_days,
        "freshness": freshness,
        "warning": warning,
        "record_count": len(records),
        "records": records
    }


def format_price_response(result):
    if result["status"] != "success":
        return result.get("message", "Market price data unavailable.")

    lines = [
        f"Market prices for {result['commodity']}",
        f"Latest arrival date: {result['latest_arrival_date']}",
        f"Data freshness: {result['freshness']}",
        ""
    ]

    for row in result["records"]:
        lines.extend([
            f"Mandi: {row['mandi_name']}, {row['district']}",
            f"Commodity: {row['commodity']}",
            f"Minimum price: Rs. {row['min_price']} / {row['unit']}",
            f"Maximum price: Rs. {row['max_price']} / {row['unit']}",
            f"Modal price: Rs. {row['modal_price']} / {row['unit']}",
            f"Source: {row.get('source_name') or row['source_url']}",
            ""
        ])

    if result.get("warning"):
        lines.append("WARNING: " + result["warning"])

    lines.append(
        "Note: Modal price is a reported market price, "
        "not a guaranteed selling price."
    )

    return "\n".join(lines)
