#!/usr/bin/env python3
"""Entrypoint wrapper so `uvicorn server:app` continues working seamlessly on Railway & local."""

from backend.main import app  # noqa: F401
