"""Temporary app so the image can start before gateway/main.py exists.

Delete this file once the real /chat service is merged and the Dockerfile
APP_MODULE points to gateway.main:app.
"""
from fastapi import FastAPI

app = FastAPI(title="SOCRATE placeholder")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
