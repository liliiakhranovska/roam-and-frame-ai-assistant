import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from app.config import settings

from app.api import router

from app.db import engine

import logging

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("app").setLevel(settings.log_level)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # The Agent SDK reads the token from the process environment, not from Settings
    if not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        raise RuntimeError("CLAUDE_CODE_OAUTH_TOKEN is not set")
    yield
    await engine.dispose()


app = FastAPI(title="Roam & Frame AI Assistant", lifespan=lifespan)
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "UP"}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=settings.server_port)