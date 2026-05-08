from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from database import init_db
from routers import problems, llm, notes, review, patterns


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="CodeLearn AI", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# API routes
app.include_router(problems.router, prefix="/api/problems", tags=["problems"])
app.include_router(llm.router, prefix="/api/llm", tags=["llm"])
app.include_router(notes.router, prefix="/api/notes", tags=["notes"])
app.include_router(review.router, prefix="/api/review", tags=["review"])
app.include_router(patterns.router, prefix="/api/patterns", tags=["patterns"])

# Serve frontend — mount last so API routes take priority
frontend_dir = Path(__file__).parent.parent / "frontend"
app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
