from fastapi import FastAPI

app = FastAPI(title="Healthcare Data Q&A")


@app.get("/health")
def health() -> dict:
    """Check that the server is running."""
    return {"status": "ok"}