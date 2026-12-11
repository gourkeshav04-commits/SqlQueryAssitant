"""
vercel_app.py
Flask serverless entrypoint for Vercel deployment of SQL Query Assistant.
"""

import json
import os
import shutil
import time
from typing import Any, Dict, Tuple

import pandas as pd
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory

from setup_database import DB_PATH, create_sqlite_database, setup_mysql_database
from sql_agent import (
    DatabaseManager,
    generate_business_summary,
    run_agent_pipeline,
    validate_query_safety,
)

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
TMP_SQLITE_PATH = "/tmp/company_sales.db"

app = Flask(__name__)


def get_sqlite_path() -> str:
    """Return a writable SQLite path on Vercel (/tmp) or the local DB path."""
    if os.environ.get("VERCEL"):
        if not os.path.exists(TMP_SQLITE_PATH):
            if os.path.exists(DB_PATH):
                shutil.copy2(DB_PATH, TMP_SQLITE_PATH)
            else:
                create_sqlite_database(TMP_SQLITE_PATH)
        return TMP_SQLITE_PATH

    if not os.path.exists(DB_PATH):
        create_sqlite_database(DB_PATH)
    return DB_PATH


def build_db_manager(db_config: Dict[str, Any]) -> DatabaseManager:
    """Construct a DatabaseManager from client configuration or environment defaults."""
    db_type = (db_config.get("db_type") or "sqlite").lower()
    if db_type == "mysql":
        return DatabaseManager(
            db_type="mysql",
            host=db_config.get("host") or os.getenv("MYSQL_HOST", "localhost"),
            port=int(db_config.get("port") or os.getenv("MYSQL_PORT", 3306)),
            user=db_config.get("user") or os.getenv("MYSQL_USER", "root"),
            password=db_config.get("password") if db_config.get("password") is not None else os.getenv("MYSQL_PASSWORD", ""),
            database=db_config.get("database") or os.getenv("MYSQL_DATABASE", "company_sales"),
        )
    return DatabaseManager(db_type="sqlite", db_path=get_sqlite_path())


def serialize_dataframe(df: pd.DataFrame) -> Tuple[list, list, list]:
    """Convert DataFrame to JSON-safe columns, rows, and numeric column names."""
    if df is None or df.empty:
        columns = df.columns.tolist() if df is not None else []
        return columns, [], []

    columns = df.columns.tolist()
    numeric_columns = df.select_dtypes(include=["number"]).columns.tolist()
    rows = json.loads(df.to_json(orient="records"))
    return columns, rows, numeric_columns


@app.route("/")
def serve_index():
    """Fallback static index handler for local Flask runs."""
    return send_from_directory(PUBLIC_DIR, "index.html")


@app.route("/api/health", methods=["GET"])
def health():
    """Report backend readiness and whether a server-side Gemini key is configured."""
    return jsonify(
        {
            "ok": True,
            "has_env_key": bool((os.getenv("GEMINI_API_KEY") or "").strip()),
            "author": "Keshav Gour",
        }
    )


@app.route("/api/analyze", methods=["POST"])
def analyze():
    """Run natural-language to SQL pipeline with safety guardrails and summary."""
    payload = request.get_json(silent=True) or {}
    question = (payload.get("question") or "").strip()
    api_key = (payload.get("api_key") or os.getenv("GEMINI_API_KEY") or "").strip()
    db_config = payload.get("db_config") or {}

    if not api_key:
        return jsonify({"success": False, "error": "Please enter your Google Gemini API Key."}), 400
    if not question:
        return jsonify({"success": False, "error": "Please enter a question to analyze."}), 400

    try:
        db_manager = build_db_manager(db_config)
        start_time = time.time()
        result = run_agent_pipeline(
            user_question=question,
            db_manager=db_manager,
            api_key=api_key,
            max_retries=3,
        )
        exec_time_ms = round((time.time() - start_time) * 1000, 1)
    except Exception as exc:
        return jsonify({"success": False, "error": str(exc)}), 500

    if result.get("security_blocked"):
        return jsonify(
            {
                "success": False,
                "security_blocked": True,
                "error": result.get("error"),
                "sql": result.get("sql", ""),
                "attempts": len(result.get("history") or []),
                "history": result.get("history") or [],
            }
        ), 400

    if not result.get("success"):
        return jsonify(
            {
                "success": False,
                "security_blocked": False,
                "error": result.get("error"),
                "sql": result.get("sql", ""),
                "attempts": result.get("attempts", 0),
                "history": result.get("history") or [],
            }
        ), 400

    df = result["df"]
    sql = result["sql"]
    columns, rows, numeric_columns = serialize_dataframe(df)
    summary = generate_business_summary(question, sql, df, api_key)

    return jsonify(
        {
            "success": True,
            "engine": db_manager.db_type,
            "sql": sql,
            "columns": columns,
            "rows": rows,
            "numeric_columns": numeric_columns,
            "row_count": len(rows),
            "exec_time_ms": exec_time_ms,
            "attempts": result.get("attempts", 1),
            "history": result.get("history") or [],
            "summary": summary,
        }
    )


@app.route("/api/execute", methods=["POST"])
def execute_sql():
    """Execute a read-only SQL query from the SQL Playground."""
    payload = request.get_json(silent=True) or {}
    sql = (payload.get("sql") or "").strip()
    db_config = payload.get("db_config") or {}

    if not sql:
        return jsonify({"success": False, "error": "Please enter a SQL query."}), 400

    is_safe, reason = validate_query_safety(sql)
    if not is_safe:
        return jsonify({"success": False, "security_blocked": True, "error": reason}), 400

    try:
        db_manager = build_db_manager(db_config)
        start_time = time.time()
        df = db_manager.execute_query(sql)
        exec_time_ms = round((time.time() - start_time) * 1000, 1)
        columns, rows, numeric_columns = serialize_dataframe(df)
        return jsonify(
            {
                "success": True,
                "engine": db_manager.db_type,
                "columns": columns,
                "rows": rows,
                "numeric_columns": numeric_columns,
                "row_count": len(rows),
                "exec_time_ms": exec_time_ms,
            }
        )
    except Exception as exc:
        return jsonify({"success": False, "error": f"SQL Error: {str(exc)}"}), 400


@app.route("/api/schema", methods=["POST"])
def inspect_schema():
    """Return database schema text, table list, and optional table preview."""
    payload = request.get_json(silent=True) or {}
    db_config = payload.get("db_config") or {}
    table = payload.get("table")
    limit = min(max(int(payload.get("limit") or 10), 1), 100)

    try:
        db_manager = build_db_manager(db_config)
        tables = db_manager.get_table_names()
        raw_schema = db_manager.get_schema_context()

        preview = None
        selected_table = table if table in tables else (tables[0] if tables else None)
        if selected_table:
            preview_df = db_manager.execute_query(f"SELECT * FROM `{selected_table}` LIMIT {limit};")
            cols, rows, num_cols = serialize_dataframe(preview_df)
            preview = {
                "table": selected_table,
                "columns": cols,
                "rows": rows,
                "numeric_columns": num_cols,
            }

        return jsonify(
            {
                "success": True,
                "engine": db_manager.db_type,
                "tables": tables,
                "raw_schema": raw_schema,
                "preview": preview,
            }
        )
    except Exception as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@app.route("/api/reset-sqlite", methods=["POST"])
def reset_sqlite():
    """Re-seed the demo SQLite database."""
    try:
        target_path = TMP_SQLITE_PATH if os.environ.get("VERCEL") else DB_PATH
        create_sqlite_database(target_path)
        return jsonify({"success": True, "message": "SQLite demo database reset successfully."})
    except Exception as exc:
        return jsonify({"success": False, "error": str(exc)}), 500


@app.route("/api/mysql-action", methods=["POST"])
def mysql_action():
    """Test MySQL connection or seed demo tables in MySQL."""
    payload = request.get_json(silent=True) or {}
    action = payload.get("action", "test")
    db_config = payload.get("db_config") or {}
    db_config["db_type"] = "mysql"

    try:
        db_manager = build_db_manager(db_config)
        if action == "seed":
            ok, msg = setup_mysql_database(
                host=db_manager.kwargs["host"],
                port=db_manager.kwargs["port"],
                user=db_manager.kwargs["user"],
                password=db_manager.kwargs["password"],
                database=db_manager.kwargs["database"],
            )
            return jsonify({"success": ok, "message": msg}), (200 if ok else 400)

        conn = db_manager.get_connection()
        conn.close()
        return jsonify({"success": True, "message": "MySQL Connected!"})
    except Exception as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
