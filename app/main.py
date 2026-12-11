from dotenv import load_dotenv
from fastapi import Depends, FastAPI

from app.llm import get_client
from app.models import QueryResponse, QuestionRequest
from app.pipeline import answer_question

load_dotenv()

app = FastAPI(title="Healthcare Data Q&A")


@app.get("/health")
def health() -> dict:
    """Check that the server is running."""
    return {"status": "ok"}


@app.post("/query", response_model=QueryResponse)
def query(request: QuestionRequest, client=Depends(get_client)):
    """Answer a plain-English question about the hospital database."""
    return answer_question(request.question, client)