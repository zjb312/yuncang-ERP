"""Serve the built UI and API together for local preview without Docker."""
from pathlib import Path
import sys

from fastapi.staticfiles import StaticFiles
import uvicorn

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / "backend"))
from main import app

if __name__ == "__main__":
    app.mount("/", StaticFiles(directory=root / "frontend/dist", html=True))
    uvicorn.run(app, host="127.0.0.1", port=8080)
