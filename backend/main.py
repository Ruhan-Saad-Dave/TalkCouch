import os

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import RedirectResponse

from src.api.v1.evaluation import evaluation_app
from src.api.v1.questions import question_app
from src.core.llm import is_user_api_key_required

load_dotenv()

app = FastAPI(
    title="Talk Couch Backend Server",
    description="Backend server for the Talk Couch application, providing APIs for question generation and response evaluation.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

_origins_env = os.getenv("CORS_ORIGINS", "")
_default_origins = [
    "http://localhost:5173",
    "http://localhost:4173",
    "http://localhost:80",
    "http://localhost",
]
allow_origins = [o.strip() for o in _origins_env.split(",") if o.strip()] or _default_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Api-Key"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


app.include_router(question_app, prefix="/api/questions")
app.include_router(evaluation_app, prefix="/api/evaluation")


@app.get("/health", tags=["health"])
async def health():
    return {
        "status": "ok",
        "requires_api_key": is_user_api_key_required(),
    }


@app.get("/")
async def root():
    return RedirectResponse(url="/docs")
