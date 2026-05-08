from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from excel_manager.api.routes_folders import router as folders_router
from excel_manager.api.routes_settings import router as settings_router
from excel_manager.api.routes_workbooks import router as workbooks_router
from excel_manager.core.config import load_config
from excel_manager.core.logging import setup_logging
from excel_manager.core.state import StateStore
from excel_manager.db.connection import create_connection
from excel_manager.db.repositories import FolderScanRepository, WorkbookRepository
from excel_manager.db.schema import initialize_schema
from excel_manager.jobs.periodic_collector import PeriodicCollectorJob
from excel_manager.jobs.scan_job_manager import ScanJobManager
from excel_manager.services.excel_collector import ExcelCollector
from excel_manager.services.folder_scanner import FolderScanner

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
    folder_scan_repository = FolderScanRepository(conn)
    collector = ExcelCollector()
    periodic_job = PeriodicCollectorJob(state_store, repository, collector)
    folder_scanner = FolderScanner(folder_scan_repository, repository)
    scan_job_manager = ScanJobManager(
        folder_scan_repository,
        folder_scanner,
        state_store,
        concurrency=config.folder_scan_concurrency,
    )

    app.state.conn = conn
    app.state.state_store = state_store
    app.state.periodic_job = periodic_job
    app.state.workbook_repository = repository
    app.state.folder_scan_repository = folder_scan_repository
    app.state.scan_job_manager = scan_job_manager

    await periodic_job.start()


@app.on_event("shutdown")
async def on_shutdown() -> None:
    periodic_job = getattr(app.state, "periodic_job", None)
    if periodic_job:
        await periodic_job.stop()

    scan_job_manager = getattr(app.state, "scan_job_manager", None)
    if scan_job_manager:
        await scan_job_manager.stop()

    conn = getattr(app.state, "conn", None)
    if conn:
        conn.close()


@app.get("/")
async def root() -> dict:
    return {"message": "ExcelManager running"}


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


app.include_router(workbooks_router)
app.include_router(settings_router)
app.include_router(folders_router)
