import sqlite3

from fastapi import FastAPI, HTTPException

from resolveai import __version__
from resolveai.config import settings
from resolveai.db.store import inventory


def create_app(database=settings.database):
    api = FastAPI(title="ResolveAI", version=__version__, docs_url=None, redoc_url=None)

    @api.get("/health")
    def health():
        return {"status": "ok", "version": __version__}

    @api.get("/ready")
    def ready():
        try:
            inventory(database)
        except (sqlite3.Error, ValueError, OSError):
            raise HTTPException(503, "Database unavailable") from None
        return {"status": "ready"}

    return api


app = create_app()
