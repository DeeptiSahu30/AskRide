import os
import re
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.llm_pick import pick_llm, to_text
from utils.etl_tools import ETLTools
from Models.schema import ETLAgentSchema
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from langchain.tools import tool


# Default storage folders (relative to the project root), used when the request names none
DEFAULT_EXTRACT_DIR = "data/extract"
DEFAULT_TRANSFORM_DIR = "data/transform"

# Separates the human-readable message from the pandas code in tool output
CODE_MARKER = "---PANDAS_CODE---"


def _result(message: str, code: str = "") -> str:
    return f"{message}\n{CODE_MARKER}\n{code}"


def _folder_from_request(folder: str, default: str) -> str:
    """
    Use the folder the user asked for (relative to the project root).
    Fall back to the default if none was given, or if the path is absolute
    or tries to leave the project with '..'.
    """
    if not folder or not folder.strip():
        return default

    cleaned = folder.strip().replace("\\", "/").strip("/")

    if not cleaned or os.path.isabs(cleaned) or ".." in cleaned.split("/"):
        return default

    return cleaned


#------------------------------------ AGENT TOOLS ------------------------------------#


@tool
def extract_load_tool(url: str, output_folder: str, format: str) -> str:
    """
    This tool extracts the data from the API (url) and saves it to the folder
    the user asked for. If no folder is given, it saves to data/extract.

    Args:
        url (str): The API endpoint from which to extract data.
        output_folder (str): The folder named in the user's request, relative to the project (for example, data/extract). Leave empty to use the default.
        format (str): The format in which to save the extracted data (csv, json, parquet).

    Returns:
        str: A message indicating the success or failure of the operation.

    """
    etl_tools = ETLTools()
    folder = _folder_from_request(output_folder, DEFAULT_EXTRACT_DIR)
    return etl_tools.extract_load(url, folder, format)


@tool
def transform_load_tool(input_file_path: str, output_folder: str, output_format: str, user_question: str) -> str:
    """
    This tool transforms the data from the specified file and saves the result
    to the folder the user asked for. If no folder is given, it saves to data/transform.

    Args:
        input_file_path (str): The path to the file containing the data to be transformed.
        output_folder (str): The folder named in the user's request, relative to the project (for example, data/transform). Leave empty to use the default.
        output_format (str): Ignored. The result is always saved as CSV.
        user_question (str): The user's request describing the transformation.

    Returns:
        str: A message indicating the success or failure of the operation.

    """
    etl_tools = ETLTools()

    input_path = etl_tools.find_input_file(input_file_path)
    if input_path is None:
        available = etl_tools.list_data_files()
        listing = ", ".join(available) if available else "none found"
        return _result(
            f"Transformation failed: could not find '{input_file_path}'. "
            f"Data files available: {listing}"
        )

    folder = _folder_from_request(output_folder, DEFAULT_TRANSFORM_DIR)
    out_folder = etl_tools.resolve_path(folder)

    input_stem = os.path.splitext(os.path.basename(input_path))[0] or "data"
    output_file = os.path.join(out_folder, f"transformed_{input_stem}.csv")

    ratings_path = etl_tools.resolve_path("data/ratings.csv")

    top_3_rows = etl_tools.transform_load_context(input_path)
    if top_3_rows.startswith(("File not found", "Unsupported")):
        return _result(f"Transformation failed: {top_3_rows}")

    ratings_context = etl_tools.transform_load_context(ratings_path)

    llm = pick_llm("gemini")

    prompt = f"""
            You are a Python Data Analyst who uses Pandas to analyze data.
            Write only Python code that performs the transformation below. No explanation,
            no comments, and no Markdown code fences.

            Rules:
            - Start with: import os, pandas as pd
            - Read the input file from this exact path: r"{input_path}"
              (use pd.read_csv for .csv files).
            - Ratings are stored in the file r"{ratings_path}", with a 'rating' column and a
              'ride_id' column. If the question needs ratings, read that file and join it to the
              input data on 'ride_id'. Ratings are whole numbers from 1 to 5, so 'rating > 4.5'
              means rating == 5.
            - Create the output folder with os.makedirs(r"{out_folder}", exist_ok=True).
            - Save the result to exactly this path: r"{output_file}" using index=False.
            - Do not print anything.

            User's question: {user_question}

            First rows of the input file ({input_path}):
            {top_3_rows}

            First rows of the ratings file ({ratings_path}):
            {ratings_context}
        """

    response = to_text(llm.invoke(prompt).content)

    # Remove Markdown fences such as ```python ... ``` if the model adds them
    pandas_code = re.sub(r"^```[a-zA-Z]*\s*", "", response.strip())
    pandas_code = re.sub(r"\s*```$", "", pandas_code).strip()

    results = etl_tools.execute_code(pandas_code)

    if results.startswith("Failed"):
        return _result(f"Transformation failed: {results}", pandas_code)

    if not os.path.exists(output_file):
        return _result(
            f"Transformation failed: the code ran but no file was created at {output_file}.",
            pandas_code,
        )

    return _result(f"Transformed data saved to {output_file}", pandas_code)


# Toolkit
tools = [extract_load_tool, transform_load_tool]

llm = pick_llm("gemini")
llm_bind = llm.bind_tools(tools)


# ---------------------------------------- AGENT GRAPH ---------------------------------------- #

def llm_node(state: ETLAgentSchema):

    messages = state.messages

    prompt = f"""
            You are a Python Data Analyst who has access to tools that can extract and load,
            transform and load data. You will be provided with a user's question
            and you would need to perform the right ETL operations as per the user's question.
            If the user names a folder to save to, pass that folder as output_folder.
            If the operation is performed then inform the user and end the coversation.
            Here's the chat history: {messages}\n
    """

    final_answer = llm_bind.invoke(prompt)

    state.messages = messages + [final_answer]

    return state


def tool_node(state: ETLAgentSchema):
    """
    This node is responsible for invoking the appropriate tool based on the user's question and the context provided by the LLM.
    """

    tools_results = []

    tools_by_name = {tool.name: tool for tool in tools}

    tool_calls = state.messages[-1].tool_calls

    for tool_call in tool_calls:

        tool = tools_by_name[tool_call['name']]
        observation = tool.invoke(tool_call['args'])

        tools_results.append(ToolMessage(content=observation, tool_call_id=tool_call['id']))

    state.messages = state.messages + tools_results

    return state


# Nodes & Edges
etl_analyst_graph = StateGraph(ETLAgentSchema)
etl_analyst_graph.add_node("llm_node", llm_node)
etl_analyst_graph.add_node("tool_node", tool_node)

etl_analyst_graph.add_edge(START, "llm_node")


def is_tool_call(state: ETLAgentSchema):
    tool_calls = state.messages[-1].tool_calls

    if tool_calls:
        return "tool_node"
    else:
        return "end"


etl_analyst_graph.add_conditional_edges(
    "llm_node", is_tool_call,
    {
        "tool_node": "tool_node",
        "end": END
    }
)

etl_analyst_graph.add_edge("tool_node", "llm_node")

etl_analyst = etl_analyst_graph.compile()


if __name__ == "__main__":
    response = etl_analyst.invoke(
        {"messages": [HumanMessage(content="Transform data/rides.csv by keeping only rides with a rating above 4.5 and save to data/transform")]}
    )
    print(response["messages"][-1].content)