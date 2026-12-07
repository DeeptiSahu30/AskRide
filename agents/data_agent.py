import os
import sys
from datetime import datetime

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.llm_pick import pick_llm, to_text
from utils.database import DatabaseUtil
from Models.schema import RouterSchema, DataAgentSchema
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from agents.etl_analyst import etl_analyst, CODE_MARKER
from agents.sql_analyst import sql_analyst


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

llm = pick_llm("gemini")

llm_router = llm.with_structured_output(RouterSchema)


def db_config():
    return {
        "host": os.environ["host"],
        "port": os.environ["port"],
        "user": os.environ["user"],
        "password": os.environ["password"],
        "dbname": os.environ["database"],
    }


# ---------------------------- DATA AGENT GRAPH ---------------------------- #

def router_node(state: DataAgentSchema):

    message = state.messages[-1].content

    route_response_dict = llm_router.invoke(message).model_dump()

    return {"route_response": route_response_dict["answer"]}


def etl_node(state: DataAgentSchema):

    message = state.messages[-1].content

    response = etl_analyst.invoke(
        {"messages": [HumanMessage(content=f"""
            {message}
    """)]}
    )

    # Tool output looks like: "<message>\n---PANDAS_CODE---\n<code>"
    tool_outputs = [m.content for m in response["messages"] if isinstance(m, ToolMessage)]

    if tool_outputs:
        etl_message, _, etl_code = str(tool_outputs[-1]).partition(CODE_MARKER)
        etl_message = etl_message.strip()
        etl_code = etl_code.strip()
    else:
        etl_message = to_text(response["messages"][-1].content)
        etl_code = ""

    lowered = etl_message.lower()
    failed = any(word in lowered for word in ["failed", "unsupported", "error"])

    state.etl_success = bool(tool_outputs) and not failed
    state.etl_message = etl_message
    state.etl_code = etl_code
    state.messages = state.messages + [response]

    return state


def sql_node(state: DataAgentSchema):

    message = state.messages[-1].content

    input_schema = {
        "messages": [],
        "user_question": f"{message}",
        "curated_ques": "",
        "prompt_query_context": "",
        "generated_sql_query": "",
        "is_safe": "No",
        "comments": "",
        "sql_query_execution_result": "",
        "final_answer": ""
    }

    response = sql_analyst.invoke(input_schema)

    query = response.get("generated_sql_query") or ""
    result = response.get("sql_query_execution_result") or ""
    is_safe = response.get("is_safe") or "No"
    comments = response.get("comments") or ""

    if not query.strip():
        success = False
        reason = "The model did not produce a SQL query for this question. Try rephrasing it."
    elif is_safe.lower() != "yes":
        success = False
        reason = f"The query was blocked by the safety check. Reason: {comments}"
    elif result.startswith("Query failed"):
        success = False
        reason = f"The query was generated but failed when it ran on the database. {result}"
    else:
        success = True
        reason = ""

    saved_path = ""

    # If the user asked to save, write the query result to data/transform
    if success and "save" in message.lower():
        try:
            out_dir = os.path.join(PROJECT_ROOT, "data", "transform")
            os.makedirs(out_dir, exist_ok=True)
            saved_path = os.path.join(out_dir, f"sql_result_{datetime.now():%Y%m%d_%H%M%S}.csv")

            db = DatabaseUtil(db_config())
            db.query_to_csv(query, saved_path)
        except Exception as e:
            success = False
            saved_path = ""
            reason = f"The query ran, but saving the result failed: {e}"

    state.sql_query = query
    state.sql_success = success
    state.sql_reason = reason
    state.saved_path = saved_path
    state.messages = state.messages + [response]

    return state


data_agent_graph = StateGraph(DataAgentSchema)

data_agent_graph.add_node("router_node", router_node)
data_agent_graph.add_node("etl_node", etl_node)
data_agent_graph.add_node("sql_node", sql_node)

data_agent_graph.add_edge(START, "router_node")


def route_edge(state: DataAgentSchema) -> str:
    if state.route_response == "sql":
        return "sql_node"
    elif state.route_response == "etl":
        return "etl_node"
    else:
        raise ValueError(f"Invalid route response: {state.route_response}")


data_agent_graph.add_conditional_edges("router_node", route_edge,
                                      {
                                          "sql_node": "sql_node",
                                          "etl_node": "etl_node"
                                      })

data_agent_graph.add_edge("sql_node", END)
data_agent_graph.add_edge("etl_node", END)

data_agent = data_agent_graph.compile()