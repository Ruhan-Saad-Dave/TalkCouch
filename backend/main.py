from contextlib import asynccontextmanager
import os

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.responses import RedirectResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.api.v1.evaluation import evaluation_app
from src.api.v1.questions import question_app
from src.core.errors import DomainError
from src.core.llm import is_user_api_key_required
from src.mcp.server import mcp_server

load_dotenv()

_mcp_http_app = mcp_server.streamable_http_app()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    async with mcp_server.session_manager.run():
        yield


class SecurityHeadersMiddleware:
    """Pure-ASGI security headers middleware (safe for NDJSON & Streamable HTTP)."""

    _HEADERS = [
        (b"cache-control", b"no-store"),
        (b"x-content-type-options", b"nosniff"),
        (b"x-frame-options", b"DENY"),
        (b"referrer-policy", b"no-referrer"),
    ]

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                existing = {k.lower() for k, _ in headers}
                for key, val in self._HEADERS:
                    if key not in existing:
                        headers.append((key, val))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_headers)


app = FastAPI(
    title="Talk Couch Backend Server",
    description=(
        "Backend server and Streamable HTTP MCP host for TalkCouch — "
        "providing APIs for communication practice, speech analytics, and response evaluation."
    ),
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

_origins_env = os.getenv("CORS_ORIGINS", "")
_default_origins = [
    "http://localhost:5173",
    "http://localhost:4173",
    "http://localhost:80",
    "http://localhost",
]
allow_origins = [o.strip() for o in _origins_env.split(",") if o.strip()] or _default_origins

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Api-Key", "Mcp-Session-Id", "MCP-Protocol-Version"],
)


@app.exception_handler(DomainError)
async def domain_error_handler(_request: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


app.include_router(question_app, prefix="/api/questions")
app.include_router(evaluation_app, prefix="/api/evaluation")
app.mount("/mcp", _mcp_http_app)


@app.get("/health", tags=["health"])
async def health():
    return {
        "status": "ok",
        "requires_api_key": is_user_api_key_required(),
        "mcp_endpoint": "/mcp",
    }


@app.get("/")
async def root():
    return RedirectResponse(url="/docs")
