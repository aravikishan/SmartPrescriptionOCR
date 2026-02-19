"""View routes -- serves the SPA frontend."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, FileResponse

router = APIRouter(tags=["views"])


@router.get("/", response_class=HTMLResponse)
async def index():
    """Serve the SPA index page."""
    import os
    html_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "frontend", "index.html"
    )
    with open(html_path, "r", encoding="utf-8") as fh:
        return HTMLResponse(content=fh.read())
