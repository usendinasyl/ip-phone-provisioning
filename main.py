"""
IP Phone Provisioning Server
Централизованная система автоматической перенастройки IP-телефонов
"""

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import uvicorn
import logging

from database import init_db
from routers import devices, configs, organizations, groups, provisioning, logs

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logging.getLogger(__name__).info("Database initialized")
    yield

app = FastAPI(
    title="IP Phone Provisioning Server",
    description="Централизованная система автоматической перенастройки IP-телефонов",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Роутеры
app.include_router(organizations.router, prefix="/api/organizations", tags=["Organizations"])
app.include_router(groups.router,        prefix="/api/groups",        tags=["Groups"])
app.include_router(devices.router,       prefix="/api/devices",       tags=["Devices"])
app.include_router(configs.router,       prefix="/api/configs",       tags=["Configs"])
app.include_router(provisioning.router,  prefix="/provision",         tags=["Provisioning"])
app.include_router(logs.router,          prefix="/api/logs",          tags=["Logs"])

@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "service": "IP Phone Provisioning Server v1.0"}

@app.get("/health", tags=["Health"])
def health():
    return {"status": "healthy"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
