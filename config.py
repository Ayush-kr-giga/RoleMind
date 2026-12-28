"""Environment configuration. No secrets are persisted by the app."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR / ".env")
def setting(name, default=""):
    value = os.getenv(name)
    if value is not None:
        return value
    try:
        import streamlit as st
        return str(st.secrets.get(name, default))
    except Exception:
        return default

DATABASE_URL = setting("DATABASE_URL", f"sqlite:///{ROOT_DIR / 'rolemind.db'}")
GROQ_API_KEY = setting("GROQ_API_KEY")
GROQ_MODEL = setting("GROQ_MODEL", "openai/gpt-oss-120b")
JSEARCH_API_KEY = setting("JSEARCH_API_KEY")
EMBEDDING_MODEL = setting("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
INDEX_DIR = ROOT_DIR / ".cache" / "faiss"
DATA_DIR = ROOT_DIR / "data"
CACHE_HOURS = max(1, int(setting("JOB_CACHE_HOURS", "12")))
STALE_DAYS = max(1, int(setting("JOB_STALE_DAYS", "30")))
REQUEST_BUDGET = max(1, min(20, int(setting("JSEARCH_REQUEST_BUDGET", "3"))))
DAILY_BUDGET = max(1, int(setting("JSEARCH_DAILY_BUDGET", "30")))
HTTP_TIMEOUT = max(5, min(120, int(setting("HTTP_TIMEOUT_SECONDS", "45"))))
