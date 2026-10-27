import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.errors import install_error_handlers
from app.resumes import router as resumes_router
from app.sessions import router as sessions_router

app = FastAPI(title="i'm ready API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)
install_error_handlers(app)
app.include_router(sessions_router)
app.include_router(resumes_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
