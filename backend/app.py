import uuid
from functools import wraps
from flask import Flask, jsonify, request
from flask_cors import CORS
from agent import ask
from auth import AuthError, verify_token
from config import MAX_UPLOAD_MB
from datasets import DatasetError, create_dataset, delete_dataset, get_dataset, list_datasets
from history import get_history_item, list_history, save_history
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = (MAX_UPLOAD_MB + 1) * 1024 * 1024
CORS(app)   
@app.errorhandler(413)
def too_large(_error):
    return jsonify({"error": f"That file is too large. The limit is {MAX_UPLOAD_MB} MB."}), 413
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
    dataset_id = data.get("dataset_id") or "shop"
    if not question:
        return jsonify({"error": "Please send a question."}), 400
    if len(question) > 500:
        return jsonify({"error": "Question is too long (max 500 characters)."}), 400 #server decides which dataset is allowed
    dataset = get_dataset(user["id"], str(dataset_id))
    if dataset is None:
        return jsonify({"error": "That dataset was not found."}), 404
    try:
        result = ask(question, dataset)
    except Exception as e:
        return jsonify({"error": f"The AI service had a problem: {str(e)[:200]}"}), 502
    if result["ok"]:
        try:
            result["history_id"] = save_history(user["id"], question, result)
        except Exception:
            app.logger.exception("Could not save history")
    return jsonify(result)
@app.get("/datasets")
@require_user
def datasets_list(user):
    return jsonify({"datasets": list_datasets(user["id"])})
@app.post("/datasets")
@require_user
def datasets_create(user):
    file = request.files.get("file")
    if file is None or not file.filename:
        return jsonify({"error": "Please choose a CSV file."}), 400
    if not file.filename.lower().endswith(".csv"):
        return jsonify({"error": "Please upload a .csv file."}), 400
    raw = file.read()
    if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
        return jsonify({"error": f"That file is too large. The limit is {MAX_UPLOAD_MB} MB."}), 400
    try:
        dataset = create_dataset(user["id"], file.filename, raw)
    except DatasetError as e:
        return jsonify({"error": str(e)}), 400
    except Exception:
        app.logger.exception("Upload failed")
        return jsonify({"error": "Could not save that file. Please try again."}), 500
    return jsonify(dataset), 201
@app.delete("/datasets/<dataset_id>")
@require_user
def datasets_delete(user, dataset_id):
    if not delete_dataset(user["id"], dataset_id):
        return jsonify({"error": "Not found."}), 404
    return jsonify({"deleted": True})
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