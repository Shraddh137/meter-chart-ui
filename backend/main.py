from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from db_migrate import migrate_database
from query_service_org import query_with_ollama
from .graph_service import build_chart_spec

app = FastAPI(title="SQL AI Dashboard API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"message": "Backend is alive 🚀"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/migrate")
def migrate(confirm: bool = False):
    if not confirm:
        return {"error": "Set confirm=true to run migration"}

    migrate_database()
    return {"message": "Migration completed successfully"}


@app.post("/api/ask")
def ask(payload: dict):
    question = payload.get("question")
    if not question:
        return {"success": False, "error": "question is required"}

    query_response = query_with_ollama(question)
    if not query_response.get("success"):
        return {"success": False, "query_response": query_response}

    graph_spec = build_chart_spec(question, query_response)

    return {
        "success": True,
        "question": question,
        "query_response": query_response,
        "graph_spec": graph_spec,
    }
