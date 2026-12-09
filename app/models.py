from pydantic import BaseModel, ConfigDict, Field


class QuestionRequest(BaseModel):
    """What the user sends to our API."""

    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=3, max_length=500)

class LLMSQLOutput(BaseModel):
    """The JSON Claude must send back."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    sql: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    tables_used: list[str] = Field(min_length=1)

class QueryResponse(BaseModel):
    """What our API returns when it works."""

    question: str
    sql: str
    explanation: str
    tables_used: list[str]
    columns: list[str]
    rows: list[list]
    row_count: int
    attempts: int


class ErrorResponse(BaseModel):
    """What our API returns when something fails."""

    error: str
    message: str