import os
from flask import Flask, render_template, request, jsonify
import psycopg2
from psycopg2.extras import RealDictCursor
from waitress import serve

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")

app = Flask(__name__, template_folder=TEMPLATE_DIR)

DB_CONFIG = {
    "host": "192.168.1.101",
    "port": "5432",
    "database": "BRS_GIS_DEV",
    "user": "postgres",
    "password": "BRSMAinE4445"
}

SQL_QUERY = """
    SELECT 
        start_date,
        job_no,
        rev_no, 
        client_name,
        primary_contact AS owner,
        locus_addr,
        town,
        is_there_a_deadline,
        active,
        drone,
        schedule_chris,
        res_dept,
        field_work,
        cad,
        res_dept_2,
        chris_2nd_visit,
        cad_changes,
        review_by_nick,
        back_to_cad_or_research,
        nicholas_review_2,
        prelim_to_client,
        response_client,
        remove_prelim,
        invoicing,
        finalize_plan,
        close_case_gis,
        three_copies,
        file_w_registry,
        date_file_closed,
        sid
    FROM brs_jobs
    WHERE active IS TRUE
    ORDER BY job_no DESC;
"""

BOOLEAN_FIELDS = {
    "active",
    "drone",
    "schedule_chris",
    "res_dept",
    "field_work",
    "cad",
    "res_dept_2",
    "chris_2nd_visit",
    "cad_changes",
    "review_by_nick",
    "back_to_cad_or_research",
    "nicholas_review_2",
    "prelim_to_client",
    "response_client",
    "remove_prelim",
    "invoicing",
    "finalize_plan",
    "close_case_gis",
    "three_copies",
    "file_w_registry"
}

DATE_FIELDS = {"start_date", "is_there_a_deadline", "date_file_closed"}
ALLOWED_UPDATE_FIELDS = BOOLEAN_FIELDS | DATE_FIELDS


def get_db_connection():
    return psycopg2.connect(**DB_CONFIG)


@app.route("/")
def index():
    conn = None
    try:
        conn = get_db_connection()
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
        return jsonify({"success": False, "error": "Missing sid identifier"}), 400

    if field not in ALLOWED_UPDATE_FIELDS:
        return jsonify({"success": False, "error": f"Field '{field}' is not editable"}), 400

    if field in BOOLEAN_FIELDS:
        db_value = bool(value)
    elif field in DATE_FIELDS:
        db_value = value if value else None

    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            query = f"UPDATE brs_jobs SET {field} = %s WHERE sid = %s;"
            cur.execute(query, (db_value, row_sid))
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
    print("Serving BRS Jobs on http://127.0.0.1:5000")
    serve(app, host="127.0.0.1", port=5000)
