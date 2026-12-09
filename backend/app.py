import uuid
from functools import wraps
from flask import Flask, jsonify, request
from flask_cors import CORS
from agent import ask
from auth import AuthError, verify_token
from history import get_history_item, list_history, save_history
app = Flask(__name__)
CORS(app)   
def require_user(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify({"error": "Please sign in to continue."}), 401
        try:
            user = verify_token(header[7:])
        except AuthError as e:
            return jsonify({"error": str(e)}), 401
        return view(user, *args, **kwargs)
    return wrapper
@app.get("/health")
def health():
    return jsonify({"status": "ok"})
@app.post("/ask")
@require_user
def ask_endpoint(user):
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"error": "Please send a question."}), 400
    if len(question) > 500:
        return jsonify({"error": "Question is too long (max 500 characters)."}), 400
    try:
        result = ask(question)
    except Exception as e:
        return jsonify({"error": f"The AI service had a problem: {str(e)[:200]}"}), 502
    if result["ok"]:
        try:
            result["history_id"] = save_history(user["id"], question, result)
        except Exception:
            app.logger.exception("Could not save history")
    return jsonify(result)
@app.get("/history")
@require_user
def history_list(user):
    return jsonify({"items": list_history(user["id"])})
@app.get("/history/<item_id>")
@require_user
def history_item(user, item_id):
    try:
        uuid.UUID(item_id)
    except ValueError:
        return jsonify({"error": "Not found."}), 404
    item = get_history_item(user["id"], item_id)
    if item is None:
        return jsonify({"error": "Not found."}), 404
    return jsonify(item)
if __name__ == "__main__":
    app.run(port=5000, debug=True)