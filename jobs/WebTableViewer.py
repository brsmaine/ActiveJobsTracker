import os
import json
from contextlib import contextmanager
from flask import Flask, render_template, request, jsonify
import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool
from cryptography.fernet import Fernet
from waitress import serve

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
KEY_PATH = os.path.join(BASE_DIR, "secret.key")

app = Flask(__name__, template_folder=TEMPLATE_DIR)


def load_db_config():
    if not os.path.exists(KEY_PATH):
        raise FileNotFoundError(
            f"Encryption key not found at {KEY_PATH}. Run encrypt_config.py first."
        )
    if not os.path.exists(CONFIG_PATH):
        raise FileNotFoundError(
            f"Configuration file not found at {CONFIG_PATH}. Run encrypt_config.py first."
        )

    with open(KEY_PATH, "rb") as key_file:
        key = key_file.read().strip()

    with open(CONFIG_PATH, "r", encoding="utf-8") as cfg_file:
        cfg = json.load(cfg_file)

    fernet = Fernet(key)
    decrypted_password = fernet.decrypt(cfg["encrypted_password"].encode("utf-8")).decode("utf-8")

    return {
        "host": cfg["host"],
        "port": str(cfg.get("port", "5432")),
        "database": cfg["database"],
        "user": cfg["user"],
        "password": decrypted_password,
    }


DB_CONFIG = load_db_config()
db_pool = ThreadedConnectionPool(minconn=1, maxconn=10, **DB_CONFIG)


@contextmanager
def get_db_conn():
    conn = db_pool.getconn()
    try:
        yield conn
    finally:
        db_pool.putconn(conn)


def check_has_last_modified():
    try:
        with get_db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_name = 'brs_jobs'
                      AND column_name = 'last_modified';
                    """
                )
                return cur.fetchone() is not None
    except Exception:
        return False


HAS_LAST_MODIFIED = check_has_last_modified()


def get_env_context():
    db_name = DB_CONFIG.get("database", "UNKNOWN")
    upper_db = db_name.upper()
    if "PRD" in upper_db or "PROD" in upper_db:
        return {"db_name": db_name, "env_label": "PRD", "env_class": "prd-badge"}
    return {"db_name": db_name, "env_label": "DEV", "env_class": "dev-badge"}


SQL_QUERY = """
    SELECT
        sid, start_date, job_no, rev_no, client_name,
        owner, locus_addr, town,
        is_there_a_deadline, active, drone, wetlands, schedule_chris,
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
    "active", "drone", "wetlands", "schedule_chris", "res_dept", "field_work",
    "cad", "res_dept_2", "chris_2nd_visit", "cad_changes",
    "review_by_nick", "back_to_cad_or_research", "nicholas_review_2",
    "prelim_to_client", "response_client", "remove_prelim",
    "invoicing", "finalize_plan", "close_case_gis",
    "three_copies", "file_w_registry"
}
DATE_FIELDS = {"start_date", "is_there_a_deadline", "date_file_closed"}
TEXT_FIELDS = {"owner"}
ALLOWED_UPDATE_FIELDS = BOOLEAN_FIELDS | DATE_FIELDS | TEXT_FIELDS | {"highlighted_col"}


def serialize_row(row):
    out = dict(row)
    for field in DATE_FIELDS:
        val = out.get(field)
        out[field] = val.strftime("%Y-%m-%d") if val else ""
    return out


@app.route("/")
def index():
    env_ctx = get_env_context()
    try:
        with get_db_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(SQL_QUERY)
                rows = cur.fetchall()
                return render_template("index.html", rows=rows, error=None, **env_ctx)
    except Exception as e:
        return render_template("index.html", rows=[], error=str(e), **env_ctx)


@app.route("/api/jobs", methods=["GET"])
def api_jobs():
    try:
        with get_db_conn() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(SQL_QUERY)
                rows = [serialize_row(r) for r in cur.fetchall()]
                return jsonify({"success": True, "rows": rows})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/update", methods=["POST"])
def update_job():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"success": False, "error": "Invalid JSON payload"}), 400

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

    try:
        with get_db_conn() as conn:
            try:
                with conn.cursor() as cur:
                    if HAS_LAST_MODIFIED:
                        cur.execute(
                            f"UPDATE brs_jobs SET {field} = %s, last_modified = NOW() WHERE sid = %s;",
                            (db_value, row_sid),
                        )
                    else:
                        cur.execute(
                            f"UPDATE brs_jobs SET {field} = %s WHERE sid = %s;",
                            (db_value, row_sid),
                        )
                    conn.commit()
                return jsonify({"success": True})
            except Exception as e:
                conn.rollback()
                return jsonify({"success": False, "error": str(e)}), 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


if __name__ == "__main__":
    serve(app, host="127.0.0.1", port=5001)
