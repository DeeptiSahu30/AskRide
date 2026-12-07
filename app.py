import html
import os
import re

import streamlit as st
from langchain_core.messages import HumanMessage

# Copy Streamlit Cloud secrets into environment variables before the
# agents are imported, because they read os.environ when they load
for key, value in st.secrets.items():
    os.environ.setdefault(key, str(value))

from agents.data_agent import data_agent  # noqa: E402

st.set_page_config(
    page_title="AI Data Agent",
    page_icon="🤖",
    layout="centered",
    initial_sidebar_state="expanded",
)


CSS = """
<style>
.hero {
    background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 50%, #0ea5e9 100%);
    border-radius: 18px;
    padding: 2rem 2rem 1.6rem 2rem;
    color: white;
    margin-bottom: 1.2rem;
    box-shadow: 0 10px 30px rgba(79, 70, 229, 0.3);
}
.hero h1 { color: white; margin: 0 0 0.4rem 0; font-size: 2.1rem; }
.hero p  { margin: 0; opacity: 0.95; font-size: 1.05rem; line-height: 1.5; }
.hero .pill {
    display: inline-block;
    background: rgba(255,255,255,0.18);
    border: 1px solid rgba(255,255,255,0.35);
    border-radius: 999px;
    padding: 0.2rem 0.75rem;
    font-size: 0.8rem;
    margin: 0.9rem 0.35rem 0 0;
}
.section-title {
    font-size: 1.15rem;
    font-weight: 700;
    margin: 1.4rem 0 0.6rem 0;
}
.side-feature {
    border: 1px solid rgba(128,128,128,0.25);
    border-radius: 12px;
    padding: 0.9rem 1rem;
    margin-bottom: 0.8rem;
    background: rgba(128,128,128,0.05);
}
.side-feature .icon  { font-size: 1.3rem; }
.side-feature .title { font-weight: 700; margin: 0.3rem 0 0.2rem 0; }
.side-feature .text  { font-size: 0.88rem; opacity: 0.8; line-height: 1.45; }
.card {
    border: 1px solid rgba(128,128,128,0.25);
    border-radius: 14px;
    padding: 1.1rem 1.3rem;
    margin: 0.6rem 0 0.9rem 0;
    background: rgba(128,128,128,0.06);
}
.card-title { font-weight: 700; font-size: 1.02rem; margin-bottom: 0.35rem; }
.badge {
    display: inline-block;
    padding: 0.2rem 0.7rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    margin-right: 0.4rem;
}
.badge-success { background: rgba(34,197,94,0.15); color: #16a34a; }
.badge-error   { background: rgba(239,68,68,0.15); color: #dc2626; }
.badge-info    { background: rgba(79,70,229,0.15); color: #4f46e5; }
.muted { opacity: 0.7; font-size: 0.9rem; }
</style>
"""

st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------- Session state ---------------------------- #

if "question" not in st.session_state:
    st.session_state.question = ""
if "result" not in st.session_state:
    st.session_state.result = None


# ---------------------------- Sidebar ---------------------------- #

with st.sidebar:
    st.markdown("### 📘 What this project does")

    st.markdown(
        """
        <div class="side-feature">
            <div class="icon">💬</div>
            <div class="title">Ask in plain English</div>
            <div class="text">Type a question like "average rating by vehicle make". The agent
            writes the SQL, runs it on the database, and shows you the query.</div>
        </div>
        <div class="side-feature">
            <div class="icon">🌐</div>
            <div class="title">Pull data from APIs</div>
            <div class="text">Ask for data from a web API and it is saved as a CSV, JSON, or
            Parquet file in the folder you choose.</div>
        </div>
        <div class="side-feature">
            <div class="icon">🔄</div>
            <div class="title">Filter and transform</div>
            <div class="text">Keep only the rows you need, such as rides rated above 4.5, and
            save the result. You see the exact code that ran.</div>
        </div>
        <div class="side-feature">
            <div class="icon">🛡️</div>
            <div class="title">Safe by design</div>
            <div class="text">Every SQL query passes a safety check before it runs, and failures
            come with a clear reason instead of a crash.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------- Header ---------------------------- #

st.markdown(
    """
    <div class="hero">
        <h1>🤖 AI Data Agent</h1>
        <p>Ask questions about your ride-sharing data in plain English, pull data
        from web APIs, and transform files, all from one place. No SQL or pandas
        knowledge is needed.</p>
        <span class="pill">Postgres</span>
        <span class="pill">Gemini</span>
        <span class="pill">LangGraph</span>
        <span class="pill">Pandas</span>
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------- Input ---------------------------- #

st.markdown("<div class='section-title'>Your request</div>", unsafe_allow_html=True)

question = st.text_area(
    "What would you like to do?",
    key="question",
    placeholder="e.g. Show me the average rating for each vehicle type",
    height=110,
    label_visibility="collapsed",
)

run = st.button("Run request", type="primary", use_container_width=True)


# ---------------------------- Helpers ---------------------------- #

def render_sql_success(query, saved_path):
    st.markdown(
        """
        <div class="card">
            <span class="badge badge-success">✓ Query generated</span>
            <span class="badge badge-info">SQL</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("**Generated SQL query**")
    st.code(query, language="sql")

    if saved_path:
        st.markdown("**Saved file**")
        st.code(os.path.normpath(saved_path))


def render_sql_failure(reason, query):
    st.markdown(
        f"""
        <div class="card">
            <span class="badge badge-error">✕ No query result</span>
            <div class="card-title">Why?</div>
            <div>{html.escape(reason)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if query:
        with st.expander("View the query that was generated"):
            st.code(query, language="sql")


def render_etl_success(message, code):
    match = re.search(r"saved to (.+)$", message.strip())

    st.markdown(
        """
        <div class="card">
            <span class="badge badge-success">✓ Completed</span>
            <span class="badge badge-info">ETL</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if match:
        project_root = os.path.dirname(os.path.abspath(__file__))
        file_path = os.path.normpath(os.path.join(project_root, match.group(1).strip()))
        exists = os.path.exists(file_path)

        st.markdown("**Saved file**")
        st.code(file_path)

        col1, col2 = st.columns(2)
        with col1:
            st.metric("Storage folder", os.path.dirname(file_path) or ".")
        with col2:
            st.metric("File found on disk", "Yes" if exists else "No")
    else:
        st.write(message)

    if code:
        with st.expander("View the transformation code"):
            st.code(code, language="python")


def render_etl_failure(message, code):
    st.markdown(
        """
        <div class="card">
            <span class="badge badge-error">✕ ETL did not complete</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.code(message)

    if code:
        with st.expander("View the code that was generated"):
            st.code(code, language="python")


# ---------------------------- Run ---------------------------- #

if run:
    if not question.strip():
        st.warning("Please enter a request first.")
        st.session_state.result = None
    else:
        with st.spinner("Working on your request..."):
            try:
                response = data_agent.invoke(
                    {"messages": [HumanMessage(content=question.strip())],
                     "route_response": ""}
                )
                st.session_state.result = dict(response)
            except Exception as e:
                st.session_state.result = None
                st.error(f"Something went wrong: {e}")


# ---------------------------- Results ---------------------------- #

response = st.session_state.result

if response:
    route = response.get("route_response", "")

    st.markdown("---")
    st.markdown(
        f"<span class='muted'>Routed to</span> **{route.upper() or 'UNKNOWN'}**",
        unsafe_allow_html=True,
    )

    if route == "sql":
        if response.get("sql_success"):
            render_sql_success(response.get("sql_query", ""), response.get("saved_path", ""))
        else:
            render_sql_failure(
                response.get("sql_reason", "Unknown reason."),
                response.get("sql_query", ""),
            )

    elif route == "etl":
        message = response.get("etl_message", "")
        code = response.get("etl_code", "")
        if response.get("etl_success"):
            render_etl_success(message, code)
        else:
            render_etl_failure(message or "No details were returned.", code)

    else:
        st.error("The request could not be routed. Please try again.")