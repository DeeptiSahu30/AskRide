from agents.data_agent import data_agent
from langchain_core.messages import HumanMessage

if __name__ == "__main__":
    response = data_agent.invoke(
        {"messages":[HumanMessage(content="Transform rides.csv to filter only rides with rating > 4.0 and save as JSON")],
         "route_response": ""}
    )

    print("Route:", response["route_response"])
    print("ETL success:", response["etl_success"])
    print("Message:", response["etl_message"])