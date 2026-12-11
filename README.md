# SQL-Agent: Natural Language Database Query & Analytics Assistant

**Created by [Keshav Gour](https://github.com/gourkeshav04-commits)**

A Python application that allows non-technical users to query relational databases (MySQL and SQLite) using natural language. It generates optimized SQL queries, enforces read-only execution guardrails, handles runtime self-healing, and produces interactive Plotly charts and data summaries.

---

## Overview & Architecture

When non-technical stakeholders need data, they typically rely on data teams to write SQL queries. This tool bridges that gap by interpreting English questions, generating safe SQL, executing the query, and visualizing the results in a web dashboard.

```
User Query ("Top 5 cities with the highest sales revenue in 2025")
                         │
                         ▼
┌────────────────────────────────────────────────────────┐
│ 1. Schema Introspection Engine                         │
│ - Reads tables, columns, and data types from metadata  │
│ - Injects dynamic schema context into LLM prompt       │
└────────────────────────┬───────────────────────────────┘
                         │
                         ▼
┌────────────────────────────────────────────────────────┐
│ 2. Query Generation (Google Gemini API)                │
│ - Generates ANSI SQL matching MySQL / SQLite syntax    │
│ - Synthesizes JOINs, GROUP BYs, and aggregations       │
└────────────────────────┬───────────────────────────────┘
                         │
                         ▼
┌────────────────────────────────────────────────────────┐
│ 3. Safety Guardrails Layer                             │
│ - Validates that the query starts with SELECT or WITH  │
│ - Blocks destructive keywords (DROP, DELETE, TRUNCATE) │
│ - Prevents stacked queries (semicolon injection)       │
└────────────────────────┬───────────────────────────────┘
                         │
                         ▼
┌────────────────────────────────────────────────────────┐
│ 4. Execution & Self-Healing Loop                       │
│ - Executes SQL on connected MySQL or SQLite database   │
│ - If error occurs: passes traceback to LLM to auto-fix │
│   (Up to 3 retry attempts)                             │
└────────────────────────┬───────────────────────────────┘
                         │
                         ▼
┌────────────────────────────────────────────────────────┐
│ 5. Dashboard Output (Streamlit & Plotly)               │
│ - Generated SQL query with execution latency           │
│ - Tabular data results                                 │
│ - Interactive charts (Bar, Line, Donut, Scatter)       │
│ - Concise key takeaways and business insights          │
└────────────────────────────────────────────────────────┘
```

---

## Core Features

* **Dual Database Support:**
  * **Live MySQL:** Connects to local or remote MySQL servers with custom credentials (Host, Port, User, Password, Database).
  * **Built-in SQLite (`company_sales.db`):** Pre-seeded with 70+ customers, 25+ products, 280+ orders, and 600+ line items for immediate local testing without server setup.
* **Dynamic Schema Introspection:**
  * Discovers tables and column data types at runtime via `SHOW TABLES` and `DESCRIBE` (MySQL) or `sqlite_master` and `PRAGMA table_info` (SQLite). Works with any arbitrary database schema without hardcoding.
* **Query Safety Guardrails:**
  * Enforces read-only execution. Blocks any DDL/DML mutations (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `TRUNCATE`, `ALTER`, `GRANT`, `REVOKE`).
* **Self-Healing Execution:**
  * If a query fails due to a dialect error or column mismatch, the traceback is captured and fed back to the LLM to auto-correct the query in real-time.
* **Automated Visualizations:**
  * Inspects returned DataFrame column types and renders interactive Plotly charts (Bar, Line, Donut) with manual chart-type switching.
* **Interactive SQL Playground:**
  * Allows developers and interviewers to run custom raw SQL queries directly with performance benchmarking.

---

## Technical Challenges Solved

1. **PyMySQL Decimal Conversion for Plotly:**
   * *Problem:* PyMySQL returns SQL aggregation results (`SUM`, `AVG`, `ROUND`) as Python `decimal.Decimal` objects, which caused Plotly type errors during automatic column detection.
   * *Solution:* Added an automated numeric coercion pass (`pd.to_numeric`) across all DataFrame columns in `DatabaseManager.execute_query` before passing data to the visualization layer.
2. **Preventing Schema Hallucination:**
   * *Problem:* LLMs frequently hallucinate column names when asked domain-specific questions.
   * *Solution:* Injected real schema definitions along with sample rows into the prompt context, grounding the LLM's query generation in actual database structures.
3. **Database-Agnostic Table Previews:**
   * *Problem:* Hardcoding table names for UI previews caused crashes when switching to custom databases.
   * *Solution:* Implemented `get_table_names()` to dynamically populate the preview dropdown based on whatever database is actively connected.

---

## Database Schema (`company_sales`)

* **`customers`:** `customer_id`, `full_name`, `email`, `city`, `state`, `customer_segment`, `signup_date`
* **`products`:** `product_id`, `product_name`, `category`, `unit_price`, `stock_quantity`
* **`orders`:** `order_id`, `customer_id`, `order_date`, `total_amount`, `payment_status`, `shipping_region`
* **`order_items`:** `item_id`, `order_id`, `product_id`, `quantity`, `item_price`

---

## Setup & Installation

### 1. Clone & navigate to the project directory:
```bash
git clone https://github.com/gourkeshav04-commits/SqlQueryAssitant.git
cd SqlQueryAssitant
```

### 2. Install dependencies:
For the web / Vercel app:
```bash
pip install -r requirements.txt
```
Or, to run the Streamlit dashboard locally:
```bash
pip install -r requirements-streamlit.txt
```

### 3. Set up environment variables:
Copy `.env.example` to `.env` and add your Google Gemini API key:
```env
GEMINI_API_KEY=your_api_key_here
```
*(Get a free API key at [Google AI Studio](https://aistudio.google.com/))*

### 4. Run the application:
**Web / Vercel local server:**
```bash
python vercel_app.py
```
Then open `http://127.0.0.1:5000`.

**Streamlit dashboard:**
```bash
streamlit run app.py
```
The application will open in your browser at `http://localhost:8501`.

---

## Sample Questions to Try

* *"Top 5 cities with the highest total sales revenue"*
* *"Which product category generated the most revenue?"*
* *"Monthly revenue trend across all completed orders"*
* *"List top 5 customers with their total spending"*
* *"Show all pending orders with total amount above ₹20,000"*
* *"Find the average order value by customer segment"*

---

