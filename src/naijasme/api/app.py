"""FastAPI application factory with CORS, security headers, error handling, and static UI serving."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from naijasme.api.extended_routes import ext_router
from naijasme.api.routes import router as api_router
from naijasme.api.storage import WorkspaceStore
from naijasme.config import API_REQUEST_TIMEOUT_SEC, APP_NAME, APP_TITLE, APP_VERSION, WEB_DIR


def create_app(db_path: Path | None = None) -> FastAPI:
    app = FastAPI(
        title=APP_NAME,
        description=(
            f"{APP_TITLE}. REST API for Economic Order Quantity (EOQ), Reorder Point (ROP), "
            "Safety Stock, Multi-Product MILP Inventory Optimization (HiGHS), Conventional Baseline "
            "Comparison, Scenario Stress-Testing, Sensitivity Analysis, Monte Carlo Evaluation, "
            "and Independent 8-Point Mathematical Verification."
        ),
        version=APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.state.store = WorkspaceStore(db_path=db_path)
    app.state.sessions = {}

    # Sensible CORS policy for local development and competition demo deployment
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            "http://localhost:5500",
            "http://127.0.0.1:5500",
            "http://localhost",
            "http://127.0.0.1",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "Authorization", "X-Demo-Role", "X-Demo-Actor"],
    )

    @app.middleware("http")
    async def timeout_and_security_headers(request: Request, call_next: Any) -> Any:
        try:
            response = await asyncio.wait_for(call_next(request), timeout=API_REQUEST_TIMEOUT_SEC)
        except asyncio.TimeoutError:
            return JSONResponse(
                status_code=504,
                content={
                    "success": False,
                    "endpoint": request.url.path,
                    "error": "Request exceeded server time limit.",
                    "warnings": ["Reduce planning horizon or simulation count and try again."],
                },
            )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = []
        for err in exc.errors():
            loc = " -> ".join(str(x) for x in err.get("loc", []))
            errors.append(f"{loc}: {err.get('msg')}")
        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "endpoint": request.url.path,
                "error": "Input validation failed.",
                "details": errors,
                "warnings": errors,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        # Never expose raw internal tracebacks or secrets
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "endpoint": request.url.path,
                "error": "An internal computation error occurred while processing the request.",
                "warnings": [type(exc).__name__],
            },
        )

    app.include_router(api_router)
    app.include_router(ext_router)

    # Serve static web application assets when present
    if WEB_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

        @app.get("/", include_in_schema=False)
        def serve_index() -> FileResponse:
            return FileResponse(str(WEB_DIR / "index.html"))

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<rect width="64" height="64" rx="14" fill="#0C1E42"/>'
            '<text x="50%" y="54%" dominant-baseline="middle" text-anchor="middle" '
            'font-family="Arial,sans-serif" font-weight="700" font-size="28" fill="#FFFFFF">NS</text>'
            "</svg>"
        )
        return Response(content=svg, media_type="image/svg+xml")

    return app


app = create_app()
