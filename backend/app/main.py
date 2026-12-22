"""FastAPI application entrypoint for AuditLens."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, engine
from app.routers import ai_router, analytics_router, auth_router, docs_router

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Ensure database tables exist before serving requests."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description=(
        "AI-Powered Enterprise Content Access Analytics Platform with RBAC, "
        "ChromaDB RAG Search, and Isolation Forest Anomaly Detection."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(docs_router.router)
app.include_router(ai_router.router)
app.include_router(analytics_router.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    """Simple health probe showing active AI mode."""
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.VERSION,
        "ai_mode": "openai" if settings.llm_enabled else "local_fallback",
    }
