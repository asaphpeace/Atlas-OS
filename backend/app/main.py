import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from .routers import agents, projects, approvals, audit, market, chat, feedback, tasks, support_cases

load_dotenv()

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Atlas OS API")

origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agents.router)
app.include_router(projects.router)
app.include_router(approvals.router)
app.include_router(audit.router)
app.include_router(market.router)
app.include_router(chat.router)
app.include_router(feedback.router)
app.include_router(tasks.router)
app.include_router(support_cases.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
