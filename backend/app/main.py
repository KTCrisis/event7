"""
event7 - FastAPI Application
Point d'entrée principal
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from app.api.ai import router as ai_router
from app.cache.redis_cache import RedisCache
from app.config import get_settings
from app.db.base import DatabaseProvider
from app.db.errors import is_unique_violation
from app.db.factory import create_database

# Instances globales
settings = get_settings()
redis_cache = RedisCache()
db_client: DatabaseProvider = create_database()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / Shutdown lifecycle"""
    logger.info(f"Starting event7 [debug={settings.debug}]")

    # Startup
    await redis_cache.connect()
    await db_client.connect()
    logger.info(f"All services connected [db={type(db_client).__name__}]")

    yield

    # Shutdown
    await db_client.disconnect()
    await redis_cache.disconnect()
    logger.info("event7 stopped")


app = FastAPI(
    title="event7",
    description="Universal Schema Registry Governance Platform",
    version="0.1.0",
    lifespan=lifespan,
)



# Registered before CORS on purpose: the last middleware added is the outermost,
# and the 409 below must still go through CORS to reach a browser.
@app.middleware("http")
async def conflict_on_duplicate(request: Request, call_next):
    """A row that already exists is a client conflict (409), not a server error."""
    try:
        return await call_next(request)
    except Exception as exc:
        if is_unique_violation(exc):
            logger.info(f"Duplicate on {request.method} {request.url.path}")
            return JSONResponse(status_code=409, content={"detail": "Already exists"})
        raise


# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# === Register Routers ===
from app.api.asyncapi import router as asyncapi_router
from app.api.channels import router as channels_router
from app.api.export import router as export_router
from app.api.governance import router as governance_router
from app.api.hosted import router as hosted_router
from app.api.registries import router as registries_router
from app.api.rules import router as rules_router
from app.api.schemas import router as schemas_router

app.include_router(hosted_router)
app.include_router(registries_router)
app.include_router(schemas_router)
app.include_router(governance_router)
app.include_router(asyncapi_router)
app.include_router(ai_router)
app.include_router(rules_router)
app.include_router(channels_router)
app.include_router(export_router)

# === Health Check ===
@app.get("/health")
async def health():
    """Health check endpoint"""
    redis_ok = await redis_cache.ping()
    db_ok = db_client.ping()

    return {
        "status": "healthy" if (redis_ok and db_ok) else "degraded",
        "services": {
            "redis": "ok" if redis_ok else "error",
            "database": "ok" if db_ok else "error",
        },
        "database_provider": type(db_client).__name__,
        "version": "0.1.0",
    }


@app.get("/")
async def root():
    return {"name": "event7", "version": "0.1.0"}
