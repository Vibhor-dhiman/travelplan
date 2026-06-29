# from tavily import TavilyClient
# import os
# from dotenv import load_dotenv

# load_dotenv()

# client = TavilyClient(
#     api_key=os.getenv("TAVILT_API_KEY")
# )

# def tavily_search(query):
#     response = client.search(
#         query=query,
#         max_results=5
#     )

#     results = []

#     for i, r in enumerate(response.get("results", []), 1):
#         title   = r.get("title", "Unknown")
#         url     = r.get("url", "")
#         snippet = r.get("content", "").strip()

#         if len(snippet) > 300:
#             snippet = snippet[:300].rsplit(" ", 1)[0] + "..."

#         results.append(f"{i}. **{title}**\n {url}\n {snippet}")

#     # FIXED: Return sits outside the loop now
#     return "\n\n".join(results) if results else "No results found."








































import os
from langchain_tavily import TavilySearch
from dotenv import load_dotenv

load_dotenv()

# Verify API Key exists to avoid silent 500 crashes
if not os.getenv("TAVILY_API_KEY"):
    print("WARNING: TAVILY_API_KEY is missing from environment variables!")

try:
    # Initialize the official LangChain Tavily Search Tool
    _search_tool = TavilySearch(max_results=3)
except Exception as e:
    _search_tool = None
    print(f"Failed to initialize Tavily Search: {e}")

def tavily_search(query: str) -> str:
    """
    Executes a web search using Tavily API.
    Fallback to a clean string message if initialization or execution fails.
    """
    if not query:
        return "No search query provided."
        
    if _search_tool is None:
        return f"Tavily search is currently unavailable. (Simulated fallback result for: '{query}')"
        
    try:
        # LangChain tools use .invoke() to execute queries
        results = _search_tool.invoke({"query": query})
        return str(results)
    except Exception as e:
        # Fallback instead of raising a 500 error
        return f"Error executing Tavily search: {str(e)}. Fallback data returned for query: '{query}'."