"""Synthetic inventory service with correlated request and dependency logs."""
import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager, asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Header
from fastapi.responses import JSONResponse

LOG_LOCK = threading.Lock()
SCENARIOS = {"normal", "dependency", "latency", "bug", "traffic"}
ITEMS = [(101, "Notebook", 36), (102, "Desk lamp", 17), (103, "Keyboard", 24)]

class DependencyUnavailable(Exception):
    pass

class SimulatedBug(Exception):
    pass

class Database:
    def __init__(self, url):
        self.url = url
        self.postgres = url.startswith("postgresql://")
        self.path = url.removeprefix("sqlite:///")

    @contextmanager
    def connect(self):
        if self.postgres:
            import psycopg
            conn = psycopg.connect(self.url, connect_timeout=3)
        else:
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.path, timeout=3)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def setup(self):
        placeholder = "%s" if self.postgres else "?"
        with self.connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS inventory (id INTEGER PRIMARY KEY, name TEXT NOT NULL, quantity INTEGER NOT NULL)")
            for item in ITEMS:
                conn.execute(f"INSERT INTO inventory VALUES ({placeholder},{placeholder},{placeholder}) ON CONFLICT (id) DO NOTHING", item)

    def lookup(self, item_id, slow=False):
        placeholder = "%s" if self.postgres else "?"
        with self.connect() as conn:
            if slow:
                # Deliberately injected delay inside the database on PostgreSQL.
                # SQLite fallback uses an application-side equivalent.
                if self.postgres:
                    conn.execute("SELECT pg_sleep(0.45)")
                else:
                    time.sleep(0.45)
            row = conn.execute(f"SELECT id, name, quantity FROM inventory WHERE id={placeholder}", (item_id,)).fetchone()
        return row

def create_app(db_url=None, log_path=None):
    db = Database(db_url or os.environ.get("DATABASE_URL", "sqlite:///runtime/inventory.db"))
    path = Path(log_path or os.environ.get("LAB_LOG_PATH", "runtime/events.jsonl"))

    def emit(event, **fields):
        entry = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                 "event": event, "service": "inventory-api", "synthetic": True, **fields}
        with LOG_LOCK:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, separators=(",", ":")) + "\n")

    @asynccontextmanager
    async def lifespan(app):
        db.setup()
        yield

    app = FastAPI(title="Inventory Reliability Lab", lifespan=lifespan)

    @app.get("/health")
    def health():
        # Liveness is distinct from dependency readiness.
        return {"status": "ok", "synthetic": True}

    @app.get("/ready")
    def ready():
        try:
            db.lookup(101)
            return {"status": "ready"}
        except Exception:
            return JSONResponse({"status": "unavailable"}, status_code=503)

    @app.get("/api/inventory/{item_id}")
    def inventory(item_id: int,
                  x_lab_scenario: str = Header(default="normal"),
                  x_lab_run: str = Header(default="manual")):
        scenario = x_lab_scenario
        if scenario not in SCENARIOS:
            return JSONResponse({"error": "unknown scenario"}, status_code=400)
        # Keep user-controlled identifiers bounded in the log.
        run_id = x_lab_run[:80]
        trace = uuid.uuid4().hex
        shared = {"trace_id": trace, "run_id": run_id, "scenario": scenario,
                  "route": "/api/inventory/{id}", "item_id": item_id}
        started = time.perf_counter()
        db_start = time.perf_counter()
        db_ms = 0.0
        root = "none"
        status = 200
        try:
            if scenario == "dependency" and item_id == 101:
                raise DependencyUnavailable("injected_dependency_failure")
            row = db.lookup(item_id, slow=scenario == "latency" and item_id == 101)
            db_ms = round((time.perf_counter() - db_start) * 1000, 2)
            emit("dependency", **shared, dependency="inventory-db", outcome="ok", db_ms=db_ms)
            if scenario == "bug" and item_id == 102:
                raise SimulatedBug("injected_serialization_bug")
            if row is None:
                status, body = 404, {"error": "item not found"}
            else:
                body = {"id": row[0], "name": row[1], "quantity": row[2]}
        except SimulatedBug:
            status, root, body = 500, "serialization_bug", {"error": "internal error"}
        except Exception as exc:
            db_ms = round((time.perf_counter() - db_start) * 1000, 2)
            root = "injected_dependency_failure" if isinstance(exc, DependencyUnavailable) else "database_unavailable"
            emit("dependency", **shared, dependency="inventory-db", outcome="error", db_ms=db_ms, error_type=root)
            status, body = 503, {"error": "dependency unavailable"}
        duration = round((time.perf_counter() - started) * 1000, 2)
        emit("request", **shared, status=status, latency_ms=duration, db_ms=db_ms,
             error_type=root, level="ERROR" if status >= 500 else ("WARN" if duration >= 400 else "INFO"))
        return JSONResponse(body, status_code=status, headers={"X-Trace-ID": trace})

    return app

app = create_app()
