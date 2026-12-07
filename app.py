import json
import os
import sqlite3
from flask import Flask, jsonify, render_template, request

app = Flask(__name__, template_folder=".")

DATA_DIR = os.environ.get("DATA_DIR", ".")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "true_games.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS admin_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                state_json TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                balance REAL NOT NULL DEFAULT 10.0,
                first_deposit_done INTEGER NOT NULL DEFAULT 0,
                used_tx_json TEXT NOT NULL DEFAULT '[]',
                shamo_last_claim_ts INTEGER NOT NULL DEFAULT 0,
                activities_json TEXT NOT NULL DEFAULT '[]'
            )
            """
        )
        row = conn.execute("SELECT id FROM admin_state WHERE id = 1").fetchone()
        if not row:
            conn.execute(
                "INSERT INTO admin_state (id, state_json) VALUES (1, ?)",
                (json.dumps({}),),
            )
        conn.commit()


init_db()


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/health")
def health():
    return jsonify({"ok": True})


@app.route("/api/admin-state", methods=["GET", "POST"])
def admin_state():
    with get_db() as conn:
        if request.method == "GET":
            row = conn.execute("SELECT state_json FROM admin_state WHERE id = 1").fetchone()
            return jsonify({"ok": True, "state": json.loads(row["state_json"])})

        payload = request.get_json(silent=True) or {}
        state_obj = payload.get("state", payload)
        conn.execute(
            "UPDATE admin_state SET state_json = ? WHERE id = 1",
            (json.dumps(state_obj),),
        )
        conn.commit()
        return jsonify({"ok": True})


@app.route("/api/user/<user_id>", methods=["GET", "POST"])
def user_data(user_id):
    uid = str(user_id).strip()
    with get_db() as conn:
        if request.method == "GET":
            row = conn.execute("SELECT * FROM users WHERE user_id = ?", (uid,)).fetchone()
            if not row:
                return jsonify({"ok": True, "user": None})
            return jsonify(
                {
                    "ok": True,
                    "user": {
                        "id": row["user_id"],
                        "name": row["name"],
                        "balance": float(row["balance"]),
                        "firstDepositDone": bool(row["first_deposit_done"]),
                        "usedTxIds": json.loads(row["used_tx_json"]),
                        "shamoLastClaimTs": int(row["shamo_last_claim_ts"]),
                        "activities": json.loads(row["activities_json"]),
                    },
                }
            )

        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "Player"))
        balance = float(data.get("balance", 10.0))
        first_dep = 1 if data.get("firstDepositDone") else 0
        used_tx_json = json.dumps(data.get("usedTxIds", []))
        shamo_ts = int(data.get("shamoLastClaimTs", 0))
        activities_json = json.dumps(data.get("activities", []))

        conn.execute(
            """
            INSERT INTO users (
                user_id, name, balance, first_deposit_done,
                used_tx_json, shamo_last_claim_ts, activities_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                name = excluded.name,
                balance = excluded.balance,
                first_deposit_done = excluded.first_deposit_done,
                used_tx_json = excluded.used_tx_json,
                shamo_last_claim_ts = excluded.shamo_last_claim_ts,
                activities_json = excluded.activities_json
            """,
            (uid, name, balance, first_dep, used_tx_json, shamo_ts, activities_json),
        )
        conn.commit()
        return jsonify({"ok": True})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
