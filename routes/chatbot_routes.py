import sqlite3
from flask import Blueprint, current_app, jsonify, request
from database.db_manager import get_db_connection, log_chat

chatbot_bp = Blueprint('chatbot', __name__)

@chatbot_bp.route('/api/chat', methods=['POST'])
def chat():
    data = request.get_json(silent=True) or {}
    user_message = (data.get('message') or '').strip()

    if not user_message:
        return jsonify({'reply': 'Please type a question before sending.'}), 400

    reply_text = ""
    sources = "General"
    engine_mode = "Offline KB"

    # 1. Keyword check for government schemes & typos
    lowered_msg = user_message.lower()
    if 'scheme' in lowered_msg or 'sheme' in lowered_msg or 'pm-kisan' in lowered_msg or 'pmfby' in lowered_msg or 'govt' in lowered_msg or 'government' in lowered_msg:
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SELECT scheme_name, benefits, official_portal FROM gov_schemes LIMIT 3")
            schemes = cur.fetchall()
            conn.close()

            if schemes:
                reply_parts = ["🏛️ <strong>Key Central Government Agricultural Schemes:</strong><br>"]
                for s in schemes:
                    reply_parts.append(f"• <strong>{s['scheme_name']}:</strong> {s['benefits']} (<a href='{s['official_portal']}' target='_blank'>Portal</a>)<br>")
                reply_text = "".join(reply_parts)
                sources = "gov_schemes"
        except Exception as e:
            print("Scheme retrieval error:", e)

    # 2. Query main chatbot engine if keyword check didn't produce a response
    if not reply_text:
        try:
            if hasattr(current_app, 'chatbot') and current_app.chatbot is not None:
                res = current_app.chatbot.ask(user_message)
                if isinstance(res, dict):
                    reply_text = res.get('reply') or res.get('answer') or str(res)
                    sources = ", ".join(res.get('sources', [])) or "General"
                    engine_mode = res.get('mode', 'Offline KB')
                else:
                    reply_text = str(res)
            else:
                reply_text = f"AgroSense Assistant: Information for '{user_message}' is available in the knowledge base. Consult your local Krishi Vigyan Kendra (KVK) for guidance."
        except Exception as err:
            print("Chatbot engine execution error:", err)
            reply_text = f"AgroSense Assistant: Query regarding '{user_message}' logged. Please visit an agricultural extension office for official details."

    # Audit log turn into SQLite database
    log_chat(user_message, reply_text, matched_topic=sources, engine_mode=engine_mode)

    return jsonify({'reply': reply_text, 'sources': sources, 'mode': engine_mode})