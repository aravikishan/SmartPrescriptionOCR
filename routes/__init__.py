"""Route modules for Smart Prescription OCR."""

from routes.api import router as api_router
from routes.views import router as views_router

__all__ = ["api_router", "views_router"]
