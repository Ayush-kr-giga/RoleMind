"""Conversation state is temporary; saved candidate preferences live in SQLite."""
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages
from langchain_core.messages import AnyMessage

class AssistantState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
