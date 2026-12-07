"""Vercel entry point (native FastAPI support detects `app` here).

Locally you can also run: uvicorn app:app --reload
"""
from web.main import app  # noqa: F401
