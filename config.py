"""Application configuration loaded from environment variables."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR / ".env")

def setting(name: str, default: str) -> str:
    """Read local environment values or Streamlit Community Cloud secrets."""
    value=os.getenv(name)
    if value is not None: return value
    try:
        import streamlit as st
        value=st.secrets.get(name)
        return str(value) if value is not None else default
    except Exception:
        return default

DATABASE_URL = setting("DATABASE_URL", f"sqlite:///{ROOT_DIR / 'rolemind.db'}")
GROQ_API_KEY = setting("GROQ_API_KEY", "")
GROQ_MODEL = setting("GROQ_MODEL", "openai/gpt-oss-120b")
EMBEDDING_MODEL = setting("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
DATA_DIR = ROOT_DIR / "data"
INDEX_DIR = ROOT_DIR / ".cache" / "faiss"
