"""
sql_agent.py
Core logic for schema introspection, query generation, safety guardrails,
and automated retry handling for SQLite and MySQL.
"""

import os
import re
import sqlite3
import pandas as pd
from typing import Tuple, Dict, Any, Optional

DB_PATH = os.path.join(os.path.dirname(__file__), "company_sales.db")

try:
    import pymysql
except ImportError:
    pymysql = None

try:
    import google.generativeai as genai
except ImportError:
    genai = None


# Database connection and schema manager
class DatabaseManager:
    """Handles connections, schema introspection, and execution for SQLite and MySQL."""

    def __init__(self, db_type: str = "sqlite", **kwargs):
        self.db_type = db_type.lower()
        self.kwargs = kwargs

    def get_connection(self):
        if self.db_type == "sqlite":
            db_path = self.kwargs.get("db_path", DB_PATH)
            conn = sqlite3.connect(db_path)
            return conn
        elif self.db_type == "mysql":
            if pymysql is None:
                raise ImportError("pymysql is required for MySQL support. Run: pip install pymysql")
            conn = pymysql.connect(
                host=self.kwargs.get("host", "localhost"),
                port=int(self.kwargs.get("port", 3306)),
                user=self.kwargs.get("user", "root"),
                password=self.kwargs.get("password", ""),
                database=self.kwargs.get("database", "company_sales")
            )
            return conn
        else:
            raise ValueError(f"Unsupported database type: {self.db_type}")

    def execute_query(self, sql_query: str) -> pd.DataFrame:
        """Executes a SQL query and returns the result as a Pandas DataFrame."""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(sql_query)
            rows = cursor.fetchall()
            if cursor.description:
                columns = [col[0] for col in cursor.description]
                df = pd.DataFrame(list(rows), columns=columns)
            else:
                df = pd.DataFrame()
            cursor.close()

            # Convert SQL Decimal / numeric types so Plotly can detect and plot them
            for col in df.columns:
                try:
                    df[col] = pd.to_numeric(df[col])
                except (ValueError, TypeError):
                    pass
            return df
        finally:
            conn.close()

    def get_table_names(self) -> list:
        """Returns a list of table names dynamically from the database."""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            if self.db_type == "sqlite":
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
                tables = [row[0] for row in cursor.fetchall()]
            elif self.db_type == "mysql":
                cursor.execute("SHOW TABLES;")
                tables = [list(row.values())[0] if isinstance(row, dict) else row[0] for row in cursor.fetchall()]
            else:
                tables = []
            cursor.close()
            return tables
        except Exception:
            return []
        finally:
            conn.close()

    def get_schema_context(self) -> str:
        """Dynamically inspects tables, column types, and sample records."""
        conn = self.get_connection()
        schema_lines = []

        try:
            if self.db_type == "sqlite":
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
                tables = [row[0] for row in cursor.fetchall()]

                for table in tables:
                    cursor.execute(f"PRAGMA table_info({table});")
                    columns = cursor.fetchall()
                    col_defs = [f"{col[1]} ({col[2]})" for col in columns]
                    schema_lines.append(f"Table: `{table}`")
                    schema_lines.append(f"  Columns: {', '.join(col_defs)}")

                    # Fetch 2 sample records for context awareness
                    try:
                        cursor.execute(f"SELECT * FROM `{table}` LIMIT 2;")
                        samples = cursor.fetchall()
                        if samples:
                            schema_lines.append(f"  Sample row: {samples[0]}")
                    except Exception:
                        pass
                    schema_lines.append("")

            elif self.db_type == "mysql":
                cursor = conn.cursor()
                cursor.execute("SHOW TABLES;")
                tables = [list(row.values())[0] if isinstance(row, dict) else row[0] for row in cursor.fetchall()]

                for table in tables:
                    cursor.execute(f"DESCRIBE `{table}`;")
                    columns = cursor.fetchall()
                    col_defs = []
                    for col in columns:
                        name = col["Field"] if isinstance(col, dict) else col[0]
                        ctype = col["Type"] if isinstance(col, dict) else col[1]
                        col_defs.append(f"{name} ({ctype})")
                    schema_lines.append(f"Table: `{table}`")
                    schema_lines.append(f"  Columns: {', '.join(col_defs)}")

                    try:
                        cursor.execute(f"SELECT * FROM `{table}` LIMIT 2;")
                        samples = cursor.fetchall()
                        if samples:
                            first_sample = list(samples[0].values()) if isinstance(samples[0], dict) else samples[0]
                            schema_lines.append(f"  Sample row: {first_sample}")
                    except Exception:
                        pass
                    schema_lines.append("")

            return "\n".join(schema_lines)
        finally:
            conn.close()


# Security Guardrails: Enforce read-only queries
FORBIDDEN_KEYWORDS = [
    r"\bDROP\b", r"\bDELETE\b", r"\bTRUNCATE\b", r"\bALTER\b", 
    r"\bUPDATE\b", r"\bINSERT\b", r"\bREPLACE\s+INTO\b", r"\bGRANT\b", 
    r"\bREVOKE\b", r"\bCREATE\b", r"\bEXEC\b", r"\bEXECUTE\b",
    r"\bSHUTDOWN\b", r"\bINTO\s+OUTFILE\b", r"\bINTO\s+DUMPFILE\b"
]

def validate_query_safety(sql: str) -> Tuple[bool, Optional[str]]:
    """
    Checks that the generated SQL query is safe to execute (read-only).
    Blocks destructive DDL/DML statements and stacked semicolon injections.
    """
    clean_sql = re.sub(r"--.*$", "", sql, flags=re.MULTILINE)
    clean_sql = re.sub(r"/\*.*?\*/", "", clean_sql, flags=re.DOTALL).strip()

    # Must start with SELECT or WITH (for CTEs)
    if not re.match(r"^(SELECT|WITH)\b", clean_sql, re.IGNORECASE):
        return False, "Security check failed: Only SELECT or WITH queries are permitted."

    # Check for forbidden keywords
    for pattern in FORBIDDEN_KEYWORDS:
        if re.search(pattern, clean_sql, re.IGNORECASE):
            match = re.search(pattern, clean_sql, re.IGNORECASE).group(0)
            return False, f"Security check failed: Destructive command '{match}' is blocked."

    # Check for stacked queries
    statements = [s.strip() for s in clean_sql.split(";") if s.strip()]
    if len(statements) > 1:
        return False, "Security check failed: Multiple statements separated by semicolons are not allowed."

    return True, None


def clean_sql_output(raw_text: str) -> str:
    """Extracts raw SQL from markdown code block or plain text."""
    match = re.search(r"```(?:sql)?\s*(.*?)\s*```", raw_text, re.DOTALL | re.IGNORECASE)
    if match:
        query = match.group(1).strip()
    else:
        select_match = re.search(r"(?i)\b(SELECT|WITH)\b.*", raw_text, re.DOTALL)
        if select_match:
            query = select_match.group(0).strip()
        else:
            query = raw_text.strip()
    
    if query.endswith(";"):
        query = query[:-1].strip()
    return query


# Prompt template for SQL generation
SYSTEM_PROMPT_TEMPLATE = """You are an SQL generator for {dialect} databases.
Write a single valid {dialect} query that answers the user's question using the schema below.

Database Schema:
{schema}

Requirements:
- Output only the SQL query wrapped in a ```sql ... ``` block.
- Must be a read-only query (SELECT statement or CTE).
- Use exact table and column names from the schema.
- Use appropriate aliases for aggregated columns.
- For top-N or ranking questions, use ORDER BY with LIMIT.
"""

def call_gemini_with_fallback(prompt: str, temperature: float = 0.1) -> str:
    """Tries generating content with modern Gemini models, falling back automatically if needed."""
    if genai is None:
        raise ImportError("google-generativeai package is not installed.")
    models_to_try = [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-1.5-flash",
        "gemini-1.5-flash-latest",
        "gemini-1.5-pro"
    ]

    try:
        available = [
            m.name.replace("models/", "")
            for m in genai.list_models()
            if "generateContent" in m.supported_generation_methods
        ]
        if available:
            # Prioritize recognized models in available, then others
            models_to_try = [m for m in models_to_try if m in available] + [m for m in available if m not in models_to_try]
    except Exception:
        pass

    last_err = None
    for model_name in models_to_try:
        try:
            model = genai.GenerativeModel(model_name=model_name, generation_config={"temperature": temperature})
            response = model.generate_content(prompt)
            if response and response.text:
                return response.text
        except Exception as e:
            last_err = e
            err_str = str(e).lower()
            # If the API key is outright invalid, abort immediately to avoid masking with model not found errors
            if "api_key_invalid" in err_str or "api key not valid" in err_str or "permission_denied" in err_str:
                raise last_err
            continue

    raise last_err or RuntimeError("No compatible Gemini model found.")


def generate_sql_query(user_question: str, schema_context: str, dialect: str, api_key: str, error_feedback: Optional[str] = None, previous_sql: Optional[str] = None) -> str:
    """Calls Gemini API to generate or repair a SQL query."""
    if genai is None:
        raise ImportError("google-generativeai package is not installed.")
    genai.configure(api_key=api_key.strip())

    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(dialect=dialect.upper(), schema=schema_context)

    if error_feedback and previous_sql:
        user_message = (
            f"User Question: {user_question}\n\n"
            f"Your previous query was:\n```sql\n{previous_sql}\n```\n\n"
            f"Execution failed with error:\n{error_feedback}\n\n"
            f"Please carefully inspect the schema, fix the syntax or column mismatch, and return ONLY the corrected {dialect} query."
        )
    else:
        user_message = f"User Question: {user_question}"

    prompt = f"{system_prompt}\n\n{user_message}"
    raw_response = call_gemini_with_fallback(prompt, temperature=0.1)
    return clean_sql_output(raw_response)


def run_agent_pipeline(user_question: str, db_manager: DatabaseManager, api_key: str, max_retries: int = 3) -> Dict[str, Any]:
    """
    Executes the complete Agentic Workflow:
    1. Reads Schema
    2. Generates SQL
    3. Runs Security Guardrail
    4. Executes with Self-Healing Loop (up to max_retries)
    5. Returns DataFrame & execution metadata
    """
    schema = db_manager.get_schema_context()
    dialect = db_manager.db_type

    attempt = 0
    last_error = None
    current_sql = None
    history = []

    while attempt < max_retries:
        attempt += 1
        
        # 1. Generate SQL (with error feedback if retrying)
        current_sql = generate_sql_query(
            user_question=user_question,
            schema_context=schema,
            dialect=dialect,
            api_key=api_key,
            error_feedback=last_error,
            previous_sql=current_sql
        )
        
        history.append({"attempt": attempt, "sql": current_sql})

        # 2. Enforce Security Guardrails
        is_safe, security_reason = validate_query_safety(current_sql)
        if not is_safe:
            return {
                "success": False,
                "error": security_reason,
                "sql": current_sql,
                "history": history,
                "security_blocked": True,
                "df": None
            }

        # 3. Execute Query on Database
        try:
            df = db_manager.execute_query(current_sql)
            return {
                "success": True,
                "error": None,
                "sql": current_sql,
                "df": df,
                "history": history,
                "attempts": attempt,
                "security_blocked": False
            }
        except Exception as e:
            last_error = str(e)
            history[-1]["error"] = last_error

    # If all retries fail
    return {
        "success": False,
        "error": f"Failed after {max_retries} self-healing attempts. Last error: {last_error}",
        "sql": current_sql,
        "history": history,
        "attempts": attempt,
        "security_blocked": False,
        "df": None
    }


# Generate natural language summary of query results
def generate_business_summary(user_question: str, sql_query: str, df: pd.DataFrame, api_key: str) -> str:
    """Produces 2-3 concise bullet points summarizing the returned data."""
    if df is None or df.empty:
        return "No records matched your search criteria."
    if genai is None:
        return "Summary unavailable: google-generativeai package is not installed."

    genai.configure(api_key=api_key.strip())

    # Convert top 10 rows to plain string for prompt context
    data_preview = df.head(10).to_string(index=False)

    prompt = f"""Summarize the data results below to answer the question: "{user_question}".

SQL executed:
```sql
{sql_query}
```

Query result preview:
{data_preview}

Provide 2-3 short, clear bullet points highlighting key insights, totals, or trends shown by the data. Focus directly on the numbers and takeaways."""
    try:
        response_text = call_gemini_with_fallback(prompt, temperature=0.3)
        return response_text.strip()
    except Exception as e:
        return f"Summary unavailable: {str(e)}"
