import json
import os
import threading
import time
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

DB_FILE = os.environ.get("TRUE_GAMES_DB_FILE", "true_games_db.json")
db_lock = threading.Lock()


def now_ms():
    return int(time.time() * 1000)


def default_db():
    return {
        "admin_state": {},
        "users": {}
    }


def load_db():
    with db_lock:
        if not os.path.exists(DB_FILE):
            data = default_db()
            save_db_unlocked(data)
            return data
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return default_db()
            if not isinstance(data.get("admin_state"), dict):
                data["admin_state"] = {}
            if not isinstance(data.get("users"), dict):
                data["users"] = {}
            return data
        except Exception:
            return default_db()


def save_db_unlocked(data):
    tmp_file = f"{DB_FILE}.tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_file, DB_FILE)


def save_db(data):
    with db_lock:
        save_db_unlocked(data)


@app.route("/", methods=["GET"])
def home():
    db = load_db()
    return jsonify({
        "ok": True,
        "service": "True Games Backend",
        "users_count": len(db.get("users", {})),
        "has_admin_state": bool(db.get("admin_state"))
    })


@app.route("/api/admin-state", methods=["GET", "POST"])
def admin_state():
    db = load_db()
    if request.method == "GET":
        return jsonify({
            "ok": True,
            "state": db.get("admin_state", {})
        })

    payload = request.get_json(silent=True) or {}
    new_state = payload.get("state") if isinstance(payload.get("state"), dict) else payload
    if isinstance(new_state, dict) and len(new_state) > 0:
        current_state = db.get("admin_state", {})
        current_state.update(new_state)
        current_state["updatedAt"] = now_ms()
        db["admin_state"] = current_state
        save_db(db)

    return jsonify({
        "ok": True,
        "state": db.get("admin_state", {})
    })


@app.route("/api/user/<user_id>", methods=["GET", "POST"])
def user_record(user_id):
    uid_str = str(user_id).strip()
    db = load_db()
    users = db.get("users", {})

    if request.method == "GET":
        existing = users.get(uid_str)
        if not existing:
            existing = {
                "id": uid_str,
                "name": f"Player_{uid_str[-4:]}" if len(uid_str) >= 4 else f"Player_{uid_str}",
                "joinedAt": now_ms(),
                "lastSeenAt": now_ms(),
                "balance": 10.0,
                "firstDepositDone": False,
                "usedTxIds": [],
                "shamoLastClaimTs": 0,
                "activities": []
            }
            users[uid_str] = existing
            db["users"] = users
            save_db(db)
        return jsonify({"ok": True, "user": existing})

    payload = request.get_json(silent=True) or {}
    existing = users.get(uid_str, {
        "id": uid_str,
        "name": f"Player_{uid_str[-4:]}" if len(uid_str) >= 4 else f"Player_{uid_str}",
        "joinedAt": now_ms(),
        "lastSeenAt": now_ms(),
        "balance": 10.0,
        "firstDepositDone": False,
        "usedTxIds": [],
        "shamoLastClaimTs": 0,
        "activities": []
    })

    if not existing.get("joinedAt"):
        try:
            existing["joinedAt"] = int(payload.get("joinedAt") or now_ms())
        except (ValueError, TypeError):
            existing["joinedAt"] = now_ms()

    existing["lastSeenAt"] = now_ms()

    if "name" in payload and payload["name"]:
        existing["name"] = str(payload["name"])
    if "balance" in payload and payload["balance"] is not None:
        try:
            existing["balance"] = float(payload["balance"])
        except (ValueError, TypeError):
            pass
    if "firstDepositDone" in payload:
        existing["firstDepositDone"] = bool(payload["firstDepositDone"])
    if "usedTxIds" in payload and isinstance(payload["usedTxIds"], list):
        existing["usedTxIds"] = payload["usedTxIds"]
    if "shamoLastClaimTs" in payload and payload["shamoLastClaimTs"] is not None:
        try:
            existing["shamoLastClaimTs"] = int(payload["shamoLastClaimTs"])
        except (ValueError, TypeError):
            pass
    if "activities" in payload and isinstance(payload["activities"], list):
        existing["activities"] = payload["activities"]

    existing["id"] = uid_str
    users[uid_str] = existing
    db["users"] = users
    save_db(db)

    return jsonify({"ok": True, "user": existing})


@app.route("/api/users", methods=["GET"])
def list_users():
    db = load_db()
    users_dict = db.get("users", {})
    users_list = list(users_dict.values())
    return jsonify({
        "ok": True,
        "count": len(users_list),
        "users": users_list
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
