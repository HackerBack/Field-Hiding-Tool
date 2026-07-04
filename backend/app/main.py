from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.files import router as files_router
from app.api.routes.health import router as health_router
from app.api.routes.reviews import router as reviews_router
from app.core.config import settings

app = FastAPI(
    title="Field Hiding Tool API",
    version="0.1.0",
    description="Internal API for procurement document redaction workflows.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(files_router)
app.include_router(reviews_router)
