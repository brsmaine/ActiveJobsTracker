import json
import os
from cryptography.fernet import Fernet
from flask import Flask, render_template, request, jsonify
import psycopg2
from psycopg2.extras import RealDictCursor
from waitress import serve

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
KEY_PATH = os.path.join(BASE_DIR, "secret.key")

app = Flask(__name__, template_folder=TEMPLATE_DIR)


def load_db_config():
    if not os.path.exists(KEY_PATH):
        raise FileNotFoundError(f"Missing encryption key file: {KEY_PATH}. Run encrypt_config.py first.")
    if not os.path.exists(CONFIG_PATH):
        raise FileNotFoundError(f"Missing configuration file: {CONFIG_PATH}. Run encrypt_config.py first.")

    with open(KEY_PATH, "rb") as kf:
        key = kf.read().strip()

    with open(CONFIG_PATH, "r", encoding="utf-8") as cf:
        cfg = json.load(cf)

    cipher = Fernet(key)
    decrypted_password = cipher.decrypt(cfg["encrypted_password"].encode("utf-8")).decode("utf-8")

    return {
        "host": cfg["host"],
        "port": str(cfg["port"]),
        "database": cfg["database"],
        "user": cfg["user"],
        "password": decrypted_password
    }


DB_CONFIG = load_db_config()

SQL_QUERY = """
    SELECT
        sid, start_date, job_no, rev_no, client_name,
        owner, locus_addr, town,
        is_there_a_deadline, active, drone, schedule_chris,
        res_dept, field_work, cad, res_dept_2, chris_2nd_visit,
        cad_changes, review_by_nick, back_to_cad_or_research,
        nicholas_review_2, prelim_to_client, response_client,
        remove_prelim, invoicing, finalize_plan, close_case_gis,
        three_copies, file_w_registry, date_file_closed,
        highlighted_col
    FROM brs_jobs
    WHERE active IS TRUE
    ORDER BY job_no DESC;
"""

BOOLEAN_FIELDS = {
    "active", "drone", "schedule_chris", "res_dept", "field_work",
    "cad", "res_dept_2", "chris_2nd_visit", "cad_changes",
    "review_by_nick", "back_to_cad_or_research", "nicholas_review_2",
    "prelim_to_client", "response_client", "remove_prelim",
    "invoicing", "finalize_plan", "close_case_gis",
    "three_copies", "file_w_registry"
}
DATE_FIELDS = {"start_date", "is_there_a_deadline", "date_file_closed"}
TEXT_FIELDS = {"owner"}
ALLOWED_UPDATE_FIELDS = BOOLEAN_FIELDS | DATE_FIELDS | TEXT_FIELDS | {"highlighted_col"}


@app.route("/")
def index():
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(SQL_QUERY)
            rows = cur.fetchall()
            return render_template("index.html", rows=rows, error=None)
    except Exception as e:
        return render_template("index.html", rows=[], error=str(e))
    finally:
        if conn:
            conn.close()


@app.route("/update", methods=["POST"])
def update_job():
    data = request.get_json()
    row_sid = data.get("sid")
    field = data.get("field")
    value = data.get("value")

    if row_sid is None:
        return jsonify({"success": False, "error": "Missing sid"}), 400

    if field not in ALLOWED_UPDATE_FIELDS:
        return jsonify({"success": False, "error": "Invalid field"}), 400

    if field in BOOLEAN_FIELDS:
        db_value = bool(value)
    elif field in DATE_FIELDS:
        db_value = value if value else None
    elif field in TEXT_FIELDS:
        cleaned = str(value).strip() if value is not None else ""
        db_value = cleaned if cleaned else None
    elif field == "highlighted_col":
        if value is not None and value not in BOOLEAN_FIELDS:
            return jsonify({"success": False, "error": "Invalid highlight column"}), 400
        db_value = value

    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        with conn.cursor() as cur:
            cur.execute(f"UPDATE brs_jobs SET {field} = %s WHERE sid = %s;", (db_value, row_sid))
            conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        if conn:
            conn.close()


if __name__ == "__main__":
    serve(app, host="127.0.0.1", port=5000)
