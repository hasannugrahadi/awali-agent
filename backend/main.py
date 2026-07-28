from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.agent.service import initialize_agent_service
from backend.api import admin, auth, booking, chat, dashboard, khs


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_agent_service()
    yield


app = FastAPI(
    title="Awali AI Agent",
    description="API",
    version="1.0.0",
    lifespan=lifespan,
)

# Setup CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(khs.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
app.include_router(booking.router, prefix="/api")
app.include_router(admin.router, prefix="/api")


@app.get("/health")
def health_check():
    return {"status": "ok", "message": "Awali AI API is running"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
