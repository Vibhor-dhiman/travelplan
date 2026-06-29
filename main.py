import os
from typing import TypedDict, Annotated
import operator
import psycopg
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.postgres import PostgresSaver
from langchain_core.messages import AnyMessage, HumanMessage, AIMessage, SystemMessage
from langchain_groq import ChatGroq

from tools.flight_tool import search_flights
from tools.hotel_tool import search_hotels

from dotenv import load_dotenv
load_dotenv()

# Explicitly normalize environment variable key variants for external sub-packages
if os.getenv("TAVILT_API_KEY") and not os.getenv("TAVILY_API_KEY"):
    os.environ["TAVILY_API_KEY"] = os.getenv("TAVILT_API_KEY")

llm = ChatGroq(model="llama-3.3-70b-versatile")
DATABASE_URL = os.getenv("DATABASE_URL")

class TravelState(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]
    user_query: str
    flight_results: str
    hotel_results: str
    itinerary: str
    llm_calls: int

def flight_agent(state: TravelState):
    query = state["user_query"] if state.get("user_query") else (state["messages"][-1].content if state["messages"] else "Tokyo")
    flight_data = search_flights(query) 
    return {
        "user_query": query,
        "flight_results": flight_data,
        "messages": [AIMessage(content="Fetched flights successfully.")],
        "llm_calls": state.get("llm_calls", 0) + 1
    }

def hotel_agent(state: TravelState):
    query = state["user_query"] if state.get("user_query") else "Tokyo"
    hotel_data = search_hotels(query)
    return {
        "hotel_results": hotel_data,
        "messages": [AIMessage(content="Fetched live hotels matching destination.")],
        "llm_calls": state.get("llm_calls", 0) + 1
    }

def itinerary_agent(state: TravelState):
    prompt = f"""
    You are an AI Travel Planner. Generate a clear day-by-day travel itinerary based on this live information:
    Destination: {state['user_query']}
    Flights Available:\n{state['flight_results']}
    Hotels Selection:\n{state['hotel_results']}
    
    CRITICAL: All prices, expenses, budget targets, and estimated currency breakdowns must be given explicitly in Indian Rupees (₹ / Rs.) instead of Dollars ($). Format beautiful comprehensive markdown blocks.
    """
    response = llm.invoke([SystemMessage(content=prompt)])
    return {
        "itinerary": response.content,
        "messages": [AIMessage(content=response.content)],
        "llm_calls": state.get("llm_calls", 0) + 1
    }

def final_agent(state: TravelState):
    return {"messages": [AIMessage(content=state["itinerary"])]}

graph = StateGraph(TravelState)
graph.add_node("flight_agent", flight_agent)
graph.add_node("hotel_agent", hotel_agent)
graph.add_node("itinerary_agent", itinerary_agent)
graph.add_node("final_agent", final_agent)

graph.add_edge(START, "flight_agent")
graph.add_edge("flight_agent", "hotel_agent")
graph.add_edge("hotel_agent", "itinerary_agent")
graph.add_edge("itinerary_agent", "final_agent")
graph.add_edge("final_agent", END)

_conn = psycopg.connect(DATABASE_URL)
_conn.autocommit = True
checkpointer = PostgresSaver(_conn)
checkpointer.setup()
_conn.autocommit = False

app = graph.compile(checkpointer=checkpointer)