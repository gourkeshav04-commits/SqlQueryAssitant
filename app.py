"""
app.py
Streamlit Web Dashboard for Enterprise Text-to-SQL AI Analyst.
"""

import html
import os
import time

# NumPy 2.0 compatibility patch for older Plotly / xarray packages
import numpy as np
for attr, target in [("unicode_", np.str_), ("string_", np.bytes_), ("float_", np.float64), ("int_", np.int64)]:
    if not hasattr(np, attr):
        setattr(np, attr, target)

import pandas as pd
import streamlit as st

try:
    import plotly.express as px
except Exception:
    px = None

from dotenv import load_dotenv

from sql_agent import (
    DatabaseManager,
    run_agent_pipeline,
    generate_business_summary,
    validate_query_safety
)
from setup_database import create_sqlite_database, setup_mysql_database, DB_PATH

# Load local environment variables if available
load_dotenv()

st.set_page_config(
    page_title="SQL Query Assistant",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

CUSTOM_CSS = """
<style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
    }
    .hero-banner {
        background: linear-gradient(135deg, rgba(99, 102, 241, 0.16), rgba(6, 182, 212, 0.12));
        border: 1px solid rgba(148, 163, 184, 0.22);
        border-radius: 14px;
        padding: 1.25rem 1.5rem;
        margin-bottom: 1.25rem;
    }
    .hero-title {
        font-size: 1.85rem;
        font-weight: 700;
        margin: 0 0 0.25rem 0;
        letter-spacing: -0.02em;
    }
    .hero-subtitle {
        color: #94A3B8;
        font-size: 0.96rem;
        margin: 0 0 0.75rem 0;
    }
    .pill-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        align-items: center;
    }
    .status-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        padding: 0.25rem 0.7rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        border: 1px solid transparent;
    }
    .pill-safe {
        background-color: rgba(16, 185, 129, 0.15);
        color: #6EE7B7;
        border-color: rgba(16, 185, 129, 0.35);
    }
    .pill-info {
        background-color: rgba(99, 102, 241, 0.16);
        color: #A5B4FC;
        border-color: rgba(99, 102, 241, 0.35);
    }
    .pill-warn {
        background-color: rgba(245, 158, 11, 0.15);
        color: #FCD34D;
        border-color: rgba(245, 158, 11, 0.35);
    }
    .kpi-card {
        background-color: rgba(17, 24, 39, 0.75);
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-radius: 10px;
        padding: 0.75rem 1rem;
    }
    .kpi-label {
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #94A3B8;
        margin-bottom: 0.2rem;
    }
    .kpi-value {
        font-size: 1.15rem;
        font-weight: 600;
        color: #F8FAFC;
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def init_session_state() -> None:
    """Initialize Streamlit session state keys used across tabs."""
    defaults = {
        "user_query_input": "",
        "custom_sql_input": (
            "SELECT p.category, COUNT(DISTINCT o.order_id) AS total_orders, "
            "ROUND(SUM(oi.quantity * oi.item_price), 2) AS total_revenue\n"
            "FROM products p\n"
            "JOIN order_items oi ON p.product_id = oi.product_id\n"
            "JOIN orders o ON oi.order_id = o.order_id\n"
            "WHERE o.payment_status = 'Completed'\n"
            "GROUP BY p.category\n"
            "ORDER BY total_revenue DESC;"
        ),
        "last_ai_result": None,
        "last_custom_result": None,
        "query_history": [],
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def add_to_history(question: str, sql: str, row_count: int) -> None:
    """Record recent successful natural-language queries in session history."""
    cleaned = question.strip()
    if not cleaned:
        return
    history = [item for item in st.session_state["query_history"] if item["question"] != cleaned]
    history.insert(0, {"question": cleaned, "sql": sql, "rows": row_count})
    st.session_state["query_history"] = history[:8]


def render_kpi_cards(engine_name: str, exec_time_ms: float, row_count: int, attempts: int = 1) -> None:
    """Render execution telemetry cards above query results."""
    c1, c2, c3, c4, c5 = st.columns(5)
    cards = [
        (c1, "Security", "Read-Only Safe"),
        (c2, "Engine", html.escape(engine_name.upper())),
        (c3, "Latency", f"{exec_time_ms} ms"),
        (c4, "Rows Returned", f"{row_count:,}"),
        (c5, "Attempts", str(attempts)),
    ]
    for col, label, value in cards:
        with col:
            st.markdown(
                f'<div class="kpi-card"><div class="kpi-label">{label}</div>'
                f'<div class="kpi-value">{value}</div></div>',
                unsafe_allow_html=True,
            )


def render_results_and_chart(df: pd.DataFrame, key_prefix: str, csv_filename: str) -> None:
    """Render interactive data table, CSV export, and customizable Plotly visualization."""
    col_data, col_chart = st.columns([3, 3], gap="large")

    with col_data:
        hdr_col, dl_col = st.columns([3, 2])
        with hdr_col:
            st.subheader("Query Results")
        with dl_col:
            if not df.empty:
                st.download_button(
                    label="Download CSV",
                    data=df.to_csv(index=False).encode("utf-8"),
                    file_name=csv_filename,
                    mime="text/csv",
                    key=f"{key_prefix}_download_csv",
                    use_container_width=True,
                )

        if df.empty:
            st.info("Query executed successfully, but returned 0 rows.")
        else:
            st.dataframe(df, use_container_width=True, hide_index=True)

    with col_chart:
        st.subheader("Visualization")
        if df.empty or len(df.columns) < 2:
            st.info("Need at least 2 columns and 1 row to render a chart.")
            return

        cols = df.columns.tolist()
        num_cols = df.select_dtypes(include=["number"]).columns.tolist()
        cat_cols = [c for c in cols if c not in num_cols]

        if not num_cols:
            st.info("No numeric columns detected for plotting.")
            return

        x_choices = cat_cols + num_cols if cat_cols else cols
        ctrl1, ctrl2, ctrl3 = st.columns(3)
        with ctrl1:
            chart_type = st.selectbox(
                "Chart Type",
                ["Bar Chart", "Line Chart", "Area Chart", "Donut Chart", "Scatter"],
                key=f"{key_prefix}_chart_type",
            )
        with ctrl2:
            x_col = st.selectbox("X-Axis", x_choices, index=0, key=f"{key_prefix}_x_col")
        with ctrl3:
            y_default = 1 if len(num_cols) > 1 and x_col == num_cols[0] else 0
            y_col = st.selectbox("Y-Axis", num_cols, index=y_default, key=f"{key_prefix}_y_col")

        plot_df = df[[x_col, y_col]].dropna()
        if plot_df.empty:
            st.warning("Selected columns contain only empty values.")
            return

        if px is None:
            st.bar_chart(plot_df.set_index(x_col))
            return

        if chart_type == "Donut Chart" and (plot_df[y_col] < 0).any():
            st.warning("Donut Chart requires non-negative values. Switch to Bar or Line Chart.")
            return

        if chart_type == "Bar Chart":
            fig = px.bar(
                plot_df, x=x_col, y=y_col,
                title=f"{y_col} by {x_col}",
                color=y_col, color_continuous_scale="Tealgrn",
            )
        elif chart_type == "Line Chart":
            fig = px.line(plot_df, x=x_col, y=y_col, title=f"{y_col} trend by {x_col}", markers=True)
        elif chart_type == "Area Chart":
            fig = px.area(plot_df, x=x_col, y=y_col, title=f"{y_col} area by {x_col}")
        elif chart_type == "Donut Chart":
            fig = px.pie(plot_df, names=x_col, values=y_col, title=f"{y_col} Distribution", hole=0.45)
        else:
            fig = px.scatter(plot_df, x=x_col, y=y_col, title=f"{y_col} vs {x_col}", color=y_col)

        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(15, 23, 42, 0.45)",
            margin=dict(l=12, r=12, t=42, b=12),
        )
        st.plotly_chart(fig, use_container_width=True)


init_session_state()

# Auto-initialize SQLite DB if not present
if not os.path.exists(DB_PATH):
    create_sqlite_database()


# ---------------------------------------------------------------------
# SIDEBAR: SETTINGS, DATABASE CONNECTION & PROMPT LIBRARY
# ---------------------------------------------------------------------
with st.sidebar:
    st.title("Database & Settings")

    default_api_key = os.getenv("GEMINI_API_KEY", "")
    api_key = st.text_input(
        "Google Gemini API Key",
        value=default_api_key,
        type="password",
        help="Get a free Gemini API key from https://aistudio.google.com/"
    )
    if api_key:
        api_key = api_key.strip()
    if not api_key:
        st.warning("Enter your Gemini API Key to enable AI query generation.")

    st.divider()

    db_choice = st.radio(
        "Database Engine",
        ["Built-in SQLite (Demo)", "Live MySQL Database"],
        index=0
    )

    if db_choice == "Built-in SQLite (Demo)":
        db_manager = DatabaseManager(db_type="sqlite", db_path=DB_PATH)
        st.success("Connected to SQLite (`company_sales.db`)")
        if st.button("Reset / Re-seed SQLite DB", use_container_width=True):
            create_sqlite_database()
            st.toast("Database reset successfully!", icon="✅")
    else:
        st.subheader("MySQL Credentials")
        m_host = st.text_input("Host", value=os.getenv("MYSQL_HOST", "localhost"))
        m_port = st.number_input("Port", value=int(os.getenv("MYSQL_PORT", 3306)), step=1)
        m_user = st.text_input("Username", value=os.getenv("MYSQL_USER", "root"))
        m_pass = st.text_input("Password", value=os.getenv("MYSQL_PASSWORD", ""), type="password")
        m_name = st.text_input("Database Name", value=os.getenv("MYSQL_DATABASE", "company_sales"))

        db_manager = DatabaseManager(
            db_type="mysql",
            host=m_host,
            port=m_port,
            user=m_user,
            password=m_pass,
            database=m_name
        )

        col_m1, col_m2 = st.columns(2)
        with col_m1:
            if st.button("Test Connection", use_container_width=True):
                try:
                    conn = db_manager.get_connection()
                    conn.close()
                    st.success("MySQL Connected!")
                except Exception as e:
                    st.error(f"Failed: {str(e)}")
        with col_m2:
            if st.button("Seed MySQL Tables", use_container_width=True):
                ok, msg = setup_mysql_database(m_host, m_port, m_user, m_pass, m_name)
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)

    st.divider()

    st.subheader("Sample Questions")
    sample_queries = [
        "Top 5 cities with the highest total sales revenue",
        "Which product category generated the most revenue?",
        "Monthly revenue trend across all completed orders",
        "List top 5 customers with their total spending",
        "Show all pending orders with total amount above ₹20,000",
        "Find the average order value by customer segment"
    ]

    for q in sample_queries:
        if st.button(q, key=f"btn_{q}", use_container_width=True):
            st.session_state["user_query_input"] = q
            st.rerun()

    if st.session_state["query_history"]:
        st.divider()
        st.subheader("Recent Queries")
        for idx, item in enumerate(st.session_state["query_history"]):
            label = item["question"] if len(item["question"]) <= 44 else item["question"][:41] + "..."
            if st.button(f"{label} ({item['rows']} rows)", key=f"hist_{idx}", use_container_width=True):
                st.session_state["user_query_input"] = item["question"]
                st.rerun()

    st.divider()
    st.caption("Created by **Keshav Gour** · [GitHub](https://github.com/gourkeshav04-commits/SqlQueryAssitant)")


# ---------------------------------------------------------------------
# HERO HEADER
# ---------------------------------------------------------------------
api_pill_cls = "pill-safe" if api_key else "pill-warn"
api_pill_txt = "Gemini AI Ready" if api_key else "API Key Required"
engine_label = html.escape(db_manager.db_type.upper())

st.markdown(
    f"""
    <div class="hero-banner">
        <div class="hero-title">SQL Query Assistant</div>
        <div class="hero-subtitle">
            Ask questions in plain English to generate read-only SQL, explore interactive charts, and inspect live database schemas.
        </div>
        <div class="pill-row">
            <span class="status-pill pill-info">Engine: {engine_label}</span>
            <span class="status-pill pill-safe">Guardrails: Read-Only Enforced</span>
            <span class="status-pill {api_pill_cls}">{api_pill_txt}</span>
            <span class="status-pill pill-info">Created by Keshav Gour</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

tab1, tab2, tab3 = st.tabs(["Query Assistant", "SQL Playground", "Schema Explorer"])


# ---------------------------------------------------------------------
# TAB 1: AI DATA ANALYST (NATURAL LANGUAGE)
# ---------------------------------------------------------------------
with tab1:
    user_question = st.text_area(
        "Ask a business question in plain English:",
        key="user_query_input",
        placeholder="e.g., Which product category generated the highest total revenue in 2025?",
        height=95
    )

    col_btn1, col_btn2, _ = st.columns([1.2, 0.8, 4])
    with col_btn1:
        run_btn = st.button("Run AI Analysis", type="primary", use_container_width=True)
    with col_btn2:
        clear_btn = st.button("Clear", use_container_width=True)

    if clear_btn:
        st.session_state["last_ai_result"] = None
        st.session_state["user_query_input"] = ""
        st.rerun()

    if run_btn:
        if not api_key:
            st.error("Please provide your Google Gemini API Key in the sidebar.")
        elif not user_question.strip():
            st.warning("Please enter a question to analyze.")
        else:
            with st.spinner("Analyzing schema, generating SQL & running security checks..."):
                start_time = time.time()
                result = run_agent_pipeline(
                    user_question=user_question,
                    db_manager=db_manager,
                    api_key=api_key,
                    max_retries=3
                )
                exec_time_ms = round((time.time() - start_time) * 1000, 1)

            summary = ""
            if result.get("success"):
                with st.spinner("Generating business summary..."):
                    summary = generate_business_summary(user_question, result["sql"], result["df"], api_key)
                add_to_history(user_question, result["sql"], len(result["df"]))

            st.session_state["last_ai_result"] = {
                "result": result,
                "exec_time_ms": exec_time_ms,
                "question": user_question,
                "engine": db_manager.db_type,
                "summary": summary,
            }

    saved_ai = st.session_state.get("last_ai_result")
    if saved_ai:
        result = saved_ai["result"]
        if result.get("security_blocked"):
            st.error(f"Security Blocked: {result['error']}")
            st.code(result.get("sql", ""), language="sql")
        elif not result.get("success"):
            st.error(f"Execution Error: {result['error']}")
            if result.get("sql"):
                st.code(result["sql"], language="sql")
        else:
            df = result["df"]
            sql = result["sql"]
            attempts = result["attempts"]

            st.write("")
            render_kpi_cards(
                engine_name=saved_ai["engine"],
                exec_time_ms=saved_ai["exec_time_ms"],
                row_count=len(df),
                attempts=attempts,
            )
            st.write("")

            with st.expander("View Generated SQL & Execution Trace", expanded=True):
                st.code(sql, language="sql")
                if attempts > 1:
                    st.info(f"Query auto-corrected after {attempts - 1} retry attempt(s).")
                    for step in result["history"][:-1]:
                        st.write(f"**Attempt {step['attempt']} Failed:** `{step.get('error')}`")

            render_results_and_chart(df, key_prefix="ai", csv_filename="query_results.csv")

            if saved_ai.get("summary"):
                st.subheader("Key Takeaways")
                with st.container(border=True):
                    st.markdown(saved_ai["summary"])


# ---------------------------------------------------------------------
# TAB 2: MANUAL SQL PLAYGROUND
# ---------------------------------------------------------------------
with tab2:
    st.subheader("Interactive SQL Query Editor")
    st.caption("Write read-only SELECT or WITH queries directly to inspect data and benchmark latency.")

    custom_sql = st.text_area(
        "Enter SQL Query:",
        key="custom_sql_input",
        height=150
    )

    col_pg1, col_pg2, _ = st.columns([1.3, 0.8, 4])
    with col_pg1:
        exec_custom_btn = st.button("Execute Custom SQL", type="primary", use_container_width=True)
    with col_pg2:
        clear_custom_btn = st.button("Clear Output", use_container_width=True)

    if clear_custom_btn:
        st.session_state["last_custom_result"] = None
        st.rerun()

    if exec_custom_btn:
        is_safe, reason = validate_query_safety(custom_sql)
        if not is_safe:
            st.session_state["last_custom_result"] = {"error": reason}
        else:
            try:
                start_t = time.time()
                custom_df = db_manager.execute_query(custom_sql)
                dur = round((time.time() - start_t) * 1000, 1)
                st.session_state["last_custom_result"] = {
                    "df": custom_df,
                    "dur": dur,
                    "engine": db_manager.db_type,
                    "error": None,
                }
            except Exception as e:
                st.session_state["last_custom_result"] = {"error": f"SQL Error: {str(e)}"}

    saved_custom = st.session_state.get("last_custom_result")
    if saved_custom:
        if saved_custom.get("error"):
            st.error(saved_custom["error"])
        else:
            st.write("")
            render_kpi_cards(
                engine_name=saved_custom["engine"],
                exec_time_ms=saved_custom["dur"],
                row_count=len(saved_custom["df"]),
                attempts=1,
            )
            st.write("")
            render_results_and_chart(saved_custom["df"], key_prefix="custom", csv_filename="custom_sql_results.csv")


# ---------------------------------------------------------------------
# TAB 3: DATABASE SCHEMA EXPLORER
# ---------------------------------------------------------------------
with tab3:
    st.subheader(f"{db_manager.db_type.upper()} Schema Structure")
    st.caption("Dynamic introspection of tables, column definitions, and live records.")

    try:
        tables = db_manager.get_table_names()
        raw_schema = db_manager.get_schema_context()

        col_s1, col_s2 = st.columns([2, 3], gap="large")
        with col_s1:
            st.metric("Total Tables", len(tables))
            with st.expander("Full Schema Definition", expanded=True):
                st.code(raw_schema, language="sql")

        with col_s2:
            if tables:
                st.subheader("Table Preview")
                p1, p2 = st.columns([3, 1])
                with p1:
                    chosen_table = st.selectbox("Select table to preview:", tables)
                with p2:
                    preview_limit = st.selectbox("Rows", [10, 25, 50], index=0)

                preview_df = db_manager.execute_query(
                    f"SELECT * FROM `{chosen_table}` LIMIT {int(preview_limit)};"
                )
                st.caption(f"Showing {len(preview_df)} row(s) and {len(preview_df.columns)} column(s) from `{chosen_table}`")
                st.dataframe(preview_df, use_container_width=True, hide_index=True)
            else:
                st.info("No tables found in the connected database.")
    except Exception as e:
        st.warning(f"Schema preview currently unavailable: {str(e)}")

st.divider()
st.caption("SQL Query Assistant · Created by Keshav Gour")
