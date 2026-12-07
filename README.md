# 🤖 Ride Insights AI (AI Data Agent)

Ask questions about your ride-sharing data in plain English. The agent answers database questions with SQL, pulls data from web APIs into files, and transforms CSV files with pandas. Every answer shows the query or code behind it, so you can check the result.

Built with **LangGraph**, **Google Gemini**, **PostgreSQL**, **pandas**, and **Streamlit**.

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Architecture](#️-architecture)
- [Features](#-features)
- [Prerequisites](#-prerequisites)
- [Installation](#-installation)
- [Project Structure](#-project-structure)
- [Configuration](#️-configuration)
- [Usage](#-usage)
- [Agent Descriptions](#-agent-descriptions)
- [Data Models](#-data-models)
- [Examples](#-examples)
- [Troubleshooting](#-troubleshooting)
- [Deployment](#-deployment)
- [Contributing](#-contributing)

---

## 🎯 Overview

The system takes a natural language request and sends it to a **router**. The router decides whether the request is a database question or a file task:

- **SQL Analyst Agent**: turns questions into PostgreSQL queries, checks them for safety, runs them, and summarizes the result.
- **ETL Analyst Agent**: extracts data from an API into a file, or transforms a file with pandas code.

This project shows:

- Multi-agent orchestration with LangGraph
- Intelligent routing from natural language
- Safety validation for generated SQL
- Tool-based agents that call Python functions
- A Streamlit web interface that shows queries, saved files, and error reasons

---

## 🏗️ Architecture

```
                 ┌─────────────────────────────────┐
  Your question  │   Router (Gemini, structured)   │
  ─────────────► │   decides: sql or etl           │
                 └───────────────┬─────────────────┘
                        ┌────────┴────────┐
                        ▼                 ▼
              ┌──────────────────┐ ┌──────────────────┐
              │  SQL Analyst     │ │  ETL Analyst     │
              │  (sql_analyst.py)│ │  (etl_analyst.py)│
              └──────────────────┘ └──────────────────┘
                 │                     │
                 ├─► Curate question   ├─► Extract API → file
                 ├─► Read schema       ├─► Transform file (pandas)
                 ├─► Generate SQL      └─► Run generated code
                 ├─► Safety check
                 ├─► Run on Postgres
                 └─► Summarize answer
```

**Flow:** User input → Router → SQL or ETL node → Result (query, file path, or error) → Streamlit or terminal output

---

## ✨ Features

**Database questions**
- Plain-English questions converted to PostgreSQL queries
- The generated SQL is shown with every answer
- Results limited to 10 rows unless the question says otherwise
- Saving: add the word **"save"** to a question and the result is written to `data/transform/`

**API extraction**
- Fetches JSON from a web API and saves it as CSV, JSON, or Parquet
- Default folder: `data/extract/`. Name another folder in the request to change it

**File transformation**
- Filters, joins, and reshapes CSV files with pandas
- Finds files even if the folder is missing from the request (for example, `rides.csv` is found in `data/`)
- Shows the pandas code that ran

**Safety**
- Each SQL query passes a safety check before it runs
- Failures return a clear reason instead of crashing

**Web interface**
- Streamlit app with a request box, result cards, and a project overview in the sidebar

---

## 📦 Prerequisites

- Python 3.12+
- PostgreSQL (local or hosted)
- A Google Gemini API key
- Git (optional, for cloning)

---

## 🚀 Installation

### 1. Clone and create a virtual environment

```bash
git clone https://github.com/YOUR_USERNAME/ride-insights-ai.git
cd ride-insights-ai
python -m venv venv

# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

Main packages: `streamlit`, `langgraph`, `langchain-core`, `langchain-google-genai`, `pydantic`, `psycopg2-binary`, `pandas`, `requests`, `python-dotenv`, `pyarrow`.

### 3. Create the `.env` file

Create `.env` in the project root:

```env
GOOGLE_API_KEY=your_gemini_api_key

host=localhost
port=5432
database=data_agent_db
user=postgres
password=your_password
```

> ⚠️ Never commit `.env`. It is listed in `.gitignore`.

---

## 📁 Project Structure

```
ride-insights-ai/
├── app.py                    # Streamlit web interface
├── main.py                   # Command-line runner
├── feed_db.py                # Creates tables and loads the CSV files
├── requirements.txt          # Python packages
├── agents/
│   ├── data_agent.py         # Router and graph
│   ├── sql_analyst.py        # Database question agent
│   └── etl_analyst.py        # API extract and file transform agent
├── utils/
│   ├── database.py           # PostgreSQL helper
│   ├── etl_tools.py          # File and API helper
│   └── llm_pick.py           # Gemini model setup
├── Models/
│   └── schema.py             # State definitions (Pydantic)
└── data/
    ├── users.csv             # Sample dataset
    ├── vehicles.csv          # Sample dataset
    ├── rides.csv             # Sample dataset
    ├── payments.csv          # Sample dataset
    ├── ratings.csv           # Sample dataset
    ├── extract/              # API results
    └── transform/            # Transformed files and saved query results
```

---

## ⚙️ Configuration

### Database tables

| Table | What it holds |
|---|---|
| `users` | Riders and drivers |
| `vehicles` | Vehicles linked to drivers (`make`, `model`, `year`) |
| `rides` | Trips with time, distance, fare, and status |
| `payments` | Amount, method, and status per payment |
| `ratings` | 1 to 5 star rating per ride |

### Environment variables

| Variable | Description | Example |
|---|---|---|
| `GOOGLE_API_KEY` | Gemini API key | `AIza...` |
| `host` | PostgreSQL host | `localhost` |
| `port` | PostgreSQL port | `5432` |
| `database` | Database name | `data_agent_db` |
| `user` | PostgreSQL user | `postgres` |
| `password` | PostgreSQL password | `your_password` |

### Model selection (`utils/llm_pick.py`)

All agents use Gemini through `pick_llm()`. Change the model name in that file to use a different Gemini model.

---

## ▶️ Usage

### Load the sample data (first time only)

Make sure PostgreSQL is running and the CSV files are in `data/`, then run:

```bash
python feed_db.py
```

> ⚠️ This script clears the five tables before loading, so don't run it on data you want to keep.

### Run the web app

```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

### Run from the command line

```bash
python main.py
```

### Example requests

| Type | Request |
|---|---|
| Database | `Show me the average rating for each vehicle make` |
| Database + save | `Show me all rides with a rating above 4.5 and save them` |
| API extract | `Extract the data from https://swapi.dev/api/people/ and save it to data/extract as csv` |
| File transform | `Transform rides.csv to filter only rides with rating > 4.0 and save as JSON` |

---

## 🤖 Agent Descriptions

### 1. Data Agent (router)
**File:** `agents/data_agent.py`

- Sends each request to the Gemini router, which returns `sql` or `etl`
- Runs the SQL or ETL node
- Saves the SQL result to CSV when the request contains "save"
- Returns route, query or code, success flag, and messages

### 2. SQL Analyst Agent
**File:** `agents/sql_analyst.py`

Workflow:
1. **Curate** the question
2. **Read schema** (table and column names, sample rows)
3. **Generate** the SQL
4. **Safety check** (blocks anything that changes data)
5. **Execute** on Postgres
6. **Summarize** the answer

Safety: destructive statements are blocked, and results are limited to 10 rows by default.

### 3. ETL Analyst Agent
**File:** `agents/etl_analyst.py`

Tools:
- `extract_load_tool`: calls an API and saves the result to `data/extract/` (or the folder the user names)
- `transform_load_tool`: finds the input file, asks Gemini for pandas code, runs it, and saves to `data/transform/`

The output folder must be relative to the project. Paths that are absolute or contain `..` fall back to the default folder.

---

## 📊 Data Models

**`DataAgentSchema`**: the main state
- `messages`, `route_response`
- `sql_query`, `sql_success`, `sql_reason`, `saved_path`
- `etl_success`, `etl_message`, `etl_code`

**`AgentSchema`**: the SQL agent state (question, curated question, query, safety result, execution result, final answer)

**`ETLAgentSchema`**: the ETL agent state (messages)

**`RouterSchema`**: the router output (`answer`: `sql` or `etl`, plus comments)

---

## 💡 Examples

**Database question**
```
Show me the average rating for each vehicle make
```
The app shows the generated query and the result summary.

**Save a query result**
```
Show me all rides with a rating above 4.5 and save them
```
The app shows the query and the saved CSV path in `data/transform/`.

**API extract**
```
Extract the data from https://swapi.dev/api/people/ and save it to data/extract as csv
```
The app shows the saved file path and whether the file exists on disk.

**File transform**
```
Transform rides.csv to filter only rides with rating > 4.0 and save as JSON
```
The app shows the saved file path and the pandas code.

---

## 🚨 Troubleshooting

| Problem | Solution |
|---|---|
| `password authentication failed` | Check `host`, `user`, `password`, and `database` in `.env` |
| `GOOGLE_API_KEY` not found | Add the key to `.env` and restart the app |
| `ImportError: cannot import name 'CODE_MARKER'` | Replace `agents/etl_analyst.py` with the latest version, and delete `__pycache__` folders |
| `No such file or directory` | Run commands from the project folder, and check the file is in `data/` |
| Query fails with a syntax error | Rephrase the question. The generated SQL is sometimes invalid |
| Model "not found" error | Change the model name in `utils/llm_pick.py` to one your key can access |

---

## ☁️ Deployment

The app can run on Streamlit Community Cloud:

1. Push the project to GitHub (keep `.env` out of the repo)
2. Create a hosted PostgreSQL database (for example, Neon or Supabase) and load the data
3. On share.streamlit.io, create an app from the repo with main file `app.py`
4. Add `GOOGLE_API_KEY` and the database settings in the app's **Secrets** panel

Files saved by the app are stored on the server and are removed when the app restarts. Generated pandas code runs on the server, so limit who can access a public deployment.

---

## 🛣️ Roadmap

- Fix output format so JSON requests write `.json` files
- Use a read-only database user for queries
- Replace generated `exec` code with fixed transform operations
- Add tests for routing, path lookup, and SQL cleaning
- Add download buttons for results

---

## 🤝 Contributing

Contributions are welcome. Please:

- Follow the existing code style
- Document new agents and tools
- Keep credentials out of the code
- Consider security before adding tools that run code or access the file system
- Add tests for new functionality

---

## 📄 License

Add your license here, for example MIT.
