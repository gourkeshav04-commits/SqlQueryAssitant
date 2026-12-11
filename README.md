# SQL Query Assistant: Natural Language Database & Analytics Dashboard

**Created by [Keshav Gour](https://github.com/gourkeshav04-commits)**

**Live Demo:** [https://sql-query-assistant-gamma.vercel.app](https://sql-query-assistant-gamma.vercel.app)

A full-stack Python AI analytics application that lets users query **SQLite** and **MySQL** databases in plain English. It introspects live schemas, generates optimized SQL via the Google Gemini API, enforces read-only execution guardrails, auto-heals failed queries, and renders interactive Plotly visualizations and business takeaways.

Deployed on **Vercel** (`vercel_app.py` Flask serverless API + `public/index.html` web dashboard) with an optional local **Streamlit** dashboard (`app.py`).

---

## Live Demo Screenshots

### 1. Query Assistant (Natural Language to SQL)
![Query Assistant Live Demo](assets/query-assistant.png)

### 2. Interactive SQL Playground & Plotly Visualization
![SQL Playground Live Demo](assets/sql-playground.png)

### 3. Dynamic Schema Explorer & Table Preview
![Schema Explorer Live Demo](assets/schema-explorer.png)

---

## Overview & Architecture

```
User Question ("Top 5 cities with the highest total sales revenue")
                         │
                         ▼
┌────────────────────────────────────────────────────────┐
│ Web Dashboard (Vercel: public/index.html + Plotly.js)  │
│ or Local Streamlit UI (app.py + .streamlit/config.toml)│
└────────────────────────┬───────────────────────────────┘
                         │  REST API (/api/analyze, /api/execute, /api/schema)
                         ▼
┌────────────────────────────────────────────────────────┐
│ 1. Schema Introspection Engine (sql_agent.py)          │
│ - Reads tables, columns, and sample rows dynamically   │
│ - Injects live schema context into Gemini prompt       │
└────────────────────────┬───────────────────────────────┘
                         │
                         ▼
┌────────────────────────────────────────────────────────┐
│ 2. Query Generation (Google Gemini API)                │
│ - Generates dialect-aware SQL for SQLite / MySQL       │
│ - Synthesizes JOINs, GROUP BYs, CTEs, and aggregations │
└────────────────────────┬───────────────────────────────┘
                         │
                         ▼
┌────────────────────────────────────────────────────────┐
│ 3. Safety Guardrails Layer                             │
│ - Enforces SELECT or WITH queries only                 │
│ - Blocks DDL/DML mutations (DROP, DELETE, UPDATE, etc.)│
│ - Prevents stacked-query semicolon injections          │
└────────────────────────┬───────────────────────────────┘
                         │
                         ▼
┌────────────────────────────────────────────────────────┐
│ 4. Execution & Self-Healing Loop                       │
│ - Executes SQL on SQLite (/tmp on Vercel) or MySQL     │
│ - On error: feeds traceback back to Gemini to auto-fix │
│   (Up to 3 retry attempts)                             │
└────────────────────────┬───────────────────────────────┘
                         │
                         ▼
┌────────────────────────────────────────────────────────┐
│ 5. Results, Charts & Insights                          │
│ - KPI cards (Security, Engine, Latency, Rows, Attempts)│
│ - Interactive table + 1-click CSV export               │
│ - Plotly charts (Bar, Line, Area, Donut, Scatter)      │
│ - AI-generated key business takeaways                  │
└────────────────────────────────────────────────────────┘
```

---

## Core Features

* **Vercel Serverless Web App + Streamlit Support:**
  * Production web dashboard hosted on Vercel ([vercel_app.py](vercel_app.py) + [public/index.html](public/index.html)) with CDN-served static UI and Python serverless endpoints.
  * Includes an upgraded dark-themed Streamlit dashboard ([app.py](app.py)) for local data exploration.
* **Dual Database Support:**
  * **Built-in SQLite (`company_sales.db`):** Pre-seeded with 70+ customers, 25 products, 280+ orders, and 600+ line items for zero-setup testing (automatically copied to `/tmp/company_sales.db` on Vercel serverless functions).
  * **Live MySQL:** Connects to local or remote MySQL servers using custom credentials (Host, Port, Username, Password, Database) with built-in connection testing and table seeding.
* **Dynamic Schema Introspection:**
  * Discovers tables, column types, and sample records at runtime via `sqlite_master` / `PRAGMA table_info` (SQLite) or `SHOW TABLES` / `DESCRIBE` (MySQL).
* **Read-Only Security Guardrails:**
  * Validates every AI-generated and custom SQL query before execution, allowing only `SELECT` / `WITH` statements and blocking destructive keywords and stacked statements.
* **Self-Healing Query Loop:**
  * Automatically captures SQL execution errors and prompts Gemini to repair syntax or column mismatches (up to 3 attempts).
* **Interactive Plotly Charts & CSV Export:**
  * Supports **Bar**, **Line**, **Area**, **Donut**, and **Scatter** charts with customizable **X-Axis** and **Y-Axis** selectors plus one-click CSV download.
* **Recent Query History:**
  * Saves recent queries in session/browser storage so you can revisit and re-run analyses quickly.

---

## Project Structure

```text
├── public/
│   └── index.html              # Vercel web UI (HTML/CSS + Plotly.js)
├── assets/
│   ├── query-assistant.png     # Live demo screenshot - Query Assistant
│   ├── sql-playground.png      # Live demo screenshot - SQL Playground
│   └── schema-explorer.png     # Live demo screenshot - Schema Explorer
├── .streamlit/
│   └── config.toml             # Dark theme config for Streamlit UI
├── vercel_app.py               # Flask serverless API entrypoint for Vercel
├── app.py                      # Streamlit dashboard entrypoint
├── sql_agent.py                # Schema introspection, Gemini agent, guardrails
├── setup_database.py           # SQLite & MySQL schema/data seeder
├── company_sales.db            # Pre-seeded SQLite demo database
├── pyproject.toml              # Vercel Python runtime & entrypoint config
├── vercel.json                 # Vercel function duration & bundle exclusions
├── requirements.txt            # Core + Flask dependencies (used by Vercel)
├── requirements-streamlit.txt  # Additional dependencies for Streamlit UI
└── .env.example                # Environment variable template
```

---

## Setup & Installation

### 1. Clone the repository
```bash
git clone https://github.com/gourkeshav04-commits/SqlQueryAssitant.git
cd SqlQueryAssitant
```

### 2. Install dependencies
For the **Vercel / Flask web app**:
```bash
pip install -r requirements.txt
```

Or, to run the **Streamlit dashboard** locally:
```bash
pip install -r requirements-streamlit.txt
```

### 3. Configure environment variables
Copy `.env.example` to `.env` and add your Google Gemini API key (or paste your key directly in the app sidebar):
```env
GEMINI_API_KEY=your_api_key_here
```
*(Get a free API key at [Google AI Studio](https://aistudio.google.com/))*

### 4. Run locally
**Flask / Vercel web app:**
```bash
python vercel_app.py
```
Open `http://127.0.0.1:5000`.

**Streamlit dashboard:**
```bash
streamlit run app.py
```
Open `http://localhost:8501`.

### 5. Deploy on Vercel
This repository is preconfigured with `pyproject.toml` (`[tool.vercel] entrypoint = "vercel_app:app"`), `vercel.json`, and `public/index.html`.
1. Import `gourkeshav04-commits/SqlQueryAssitant` in Vercel.
2. Optionally add `GEMINI_API_KEY` under **Project Settings → Environment Variables**.
3. Push to `main` to trigger automatic production deployments.

---

## Database Schema (`company_sales`)

* **`customers`:** `customer_id`, `full_name`, `email`, `city`, `state`, `customer_segment`, `signup_date`
* **`products`:** `product_id`, `product_name`, `category`, `unit_price`, `stock_quantity`
* **`orders`:** `order_id`, `customer_id`, `order_date`, `total_amount`, `payment_status`, `shipping_region`
* **`order_items`:** `item_id`, `order_id`, `product_id`, `quantity`, `item_price`

---

## Sample Questions to Try

* *"Top 5 cities with the highest total sales revenue"*
* *"Which product category generated the most revenue?"*
* *"Monthly revenue trend across all completed orders"*
* *"List top 5 customers with their total spending"*
* *"Show all pending orders with total amount above ₹20,000"*
* *"Find the average order value by customer segment"*
