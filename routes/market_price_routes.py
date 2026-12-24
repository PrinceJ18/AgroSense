from flask import Blueprint, request, jsonify, current_app

from modules.market_price_service import get_latest_prices

market_price_bp = Blueprint("market_prices", __name__)


@market_price_bp.route("/api/market-prices", methods=["GET"])
def market_prices():
    commodity = request.args.get("commodity", "").strip()

    if not commodity:
        return jsonify({
            "status": "invalid",
            "message": "Please specify a commodity.",
            "records": []
        }), 400

    try:
        limit = int(request.args.get("limit", "20"))
    except (TypeError, ValueError):
        return jsonify({
            "status": "invalid",
            "message": "Limit must be a whole number.",
            "records": []
        }), 400

    if limit < 1 or limit > 100:
        return jsonify({
            "status": "invalid",
            "message": "Limit must be between 1 and 100.",
            "records": []
        }), 400

    state = request.args.get("state", "Madhya Pradesh").strip()
    district = request.args.get("district", "").strip() or None
    mandi = request.args.get("mandi", "").strip() or None

    try:
        result = get_latest_prices(
            commodity=commodity,
            state=state or None,
            district=district,
            mandi=mandi,
            limit=limit
        )

        status_code = 400 if result.get("status") == "invalid" else 200
        return jsonify(result), status_code

    except Exception:
        current_app.logger.exception("Market price API request failed")
        return jsonify({
            "status": "error",
            "message": "Market price data is temporarily unavailable.",
            "records": []
        }), 500
