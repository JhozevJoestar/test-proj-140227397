from fastapi.responses import RedirectResponse

from backend.tycoon.http import app


@app.get("/", include_in_schema=False)
def frontend():
    return RedirectResponse("/index.html")
