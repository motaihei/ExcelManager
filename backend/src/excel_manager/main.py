from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from excel_manager.api.routes_settings import router as settings_router
from excel_manager.api.routes_workbooks import router as workbooks_router
from excel_manager.core.config import load_config
from excel_manager.core.logging import setup_logging
from excel_manager.core.state import StateStore
from excel_manager.db.connection import create_connection
from excel_manager.db.repositories import WorkbookRepository
from excel_manager.db.schema import initialize_schema
from excel_manager.jobs.periodic_collector import PeriodicCollectorJob
from excel_manager.services.excel_collector import ExcelCollector

config = load_config()

app = FastAPI(title="ExcelManager")

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup() -> None:
    setup_logging(config.log_dir, config.runtime_settings.debug_logging)
    app.state.config = config

    conn = create_connection(config.db_path)
    initialize_schema(conn)

    state_store = StateStore(config.runtime_settings)
    repository = WorkbookRepository(conn, batch_commit_size=config.batch_commit_size)
    collector = ExcelCollector()
    periodic_job = PeriodicCollectorJob(state_store, repository, collector)

    app.state.conn = conn
    app.state.state_store = state_store
    app.state.periodic_job = periodic_job

    await periodic_job.start()


@app.on_event("shutdown")
async def on_shutdown() -> None:
    periodic_job = getattr(app.state, "periodic_job", None)
    if periodic_job:
        await periodic_job.stop()

    conn = getattr(app.state, "conn", None)
    if conn:
        conn.close()


@app.get("/")
async def root() -> dict:
    return {"message": "ExcelManager running"}


app.include_router(workbooks_router)
app.include_router(settings_router)
