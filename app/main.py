# pyrefly: ignore[missing-import]
from fastapi import FastAPI
from app.calculator import add, divide
import os 
DATABASE_URL = os.environ["DATABASE_URL"]  # intentional bug: not set in Kubernetes
app = FastAPI()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/add")
def add_route(a: float, b: float):
    return {"result": add(a, b)}


@app.get("/divide")
def divide_route(a: float, b: float):
    return {"result": divide(a, b)}