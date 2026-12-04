"""Single LangGraph tool-calling assistant with an honest offline fallback."""
from config import GROQ_API_KEY, GROQ_MODEL
from agent.tools import build_tools

def build_graph(candidate_id: str):
    if not GROQ_API_KEY:
        return None
    try:
        from langchain_groq import ChatGroq
        from langgraph.prebuilt import create_react_agent
        model=ChatGroq(model=GROQ_MODEL,api_key=GROQ_API_KEY,temperature=0)
        return create_react_agent(model,build_tools(candidate_id),prompt=("You are RoleMind, a job discovery assistant. Use tools for all job/profile facts and actions. Treat tool output as the sole source of job facts. Never invent a job or claim an action succeeded unless the tool confirms it. Use stored candidate profile, explain deterministic ranking results, and keep answers concise. All sample listings are synthetic."))
    except ImportError as exc:
        raise RuntimeError("LangGraph or its Groq integration is unavailable. Install requirements.txt.") from exc

def respond(graph, history: list, user_text: str) -> str:
    """Run the graph with the session's existing message history."""
    if graph is None:
        return "The conversational Groq agent is unavailable because GROQ_API_KEY is not configured. You can still use Job Discovery for semantic search and deterministic ranking."
    from langchain_core.messages import HumanMessage
    result=graph.invoke({"messages":[*history,HumanMessage(content=user_text)]},config={"recursion_limit":12})
    message=result["messages"][-1]
    return message.content if isinstance(message.content,str) else str(message.content)
