import logging

import anthropic
from dotenv import load_dotenv
from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse

from app.llm import get_client
from app.models import ErrorResponse, QueryResponse, QuestionRequest
from app.phi_check import PHIDetectedError
from app.pipeline import QueryFailedError, answer_question
from app.sql_safety import UnsafeSQLError

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler("app.log")],
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Healthcare Data Q&A")


def error_response(status_code: int, error: str, message: str) -> JSONResponse:
    """Build a JSON error response in our ErrorResponse format."""
    body = ErrorResponse(error=error, message=message)
    return JSONResponse(status_code=status_code, content=body.model_dump())


@app.get("/health")
def health() -> dict:
    """Check that the server is running."""
    return {"status": "ok"}


@app.post(
    "/query",
    response_model=QueryResponse,
    responses={400: {"model": ErrorResponse}, 502: {"model": ErrorResponse},
               503: {"model": ErrorResponse}},
)
def query(request: QuestionRequest, client=Depends(get_client)):
    """Answer a plain-English question about the hospital database."""
    try:
        return answer_question(request.question, client)
    except PHIDetectedError as e:
        logger.warning("Blocked question: personal identifiers detected")
        return error_response(400, "phi_detected", str(e))
    except UnsafeSQLError as e:
        logger.warning("Blocked unsafe SQL: %s", e)
        return error_response(400, "unsafe_sql", str(e))
    except QueryFailedError as e:
        return error_response(502, "query_failed", str(e))
    except anthropic.APIError as e:
        logger.error("Claude API error: %s", e)
        return error_response(503, "llm_unavailable", "The language model is unavailable right now.")