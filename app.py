from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.tycoon.http import app

FRONTEND_DIST = Path(__file__).resolve().parent / "frontend" / "dist"


@app.get("/", response_class=FileResponse, include_in_schema=False)
def frontend():
    return FileResponse(FRONTEND_DIST / "index.html", media_type="text/html")


app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets", check_dir=False), name="assets")
