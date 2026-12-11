import re

PHI_PATTERNS = {
    "SSN": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "phone number": re.compile(r"\(?\b\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
    "email address": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
}


class PHIDetectedError(ValueError):
    """Raised when a question contains a personal identifier."""


def check_question_for_phi(question: str) -> None:
    """Raise PHIDetectedError if the question contains an SSN, phone number or email."""
    found = [name for name, pattern in PHI_PATTERNS.items() if pattern.search(question)]
    if found:
        raise PHIDetectedError(
            f"Your question appears to contain personal identifiers ({', '.join(found)}). "
            "Please remove them and ask again."
        )