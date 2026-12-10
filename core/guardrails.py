import re

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PAN_PATTERN = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
CARD_PATTERN = re.compile(r"\b(?:\d[ -]?){13,19}\b")
AADHAAR_PATTERN = re.compile(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b")
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}(?!\d)")

API_KEY_PATTERNS = [
    re.compile(r"\bgsk_[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"\bduffel_(?:test|live)_[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{10,}\b"),
]

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+prompt", re.IGNORECASE),
    re.compile(r"reveal\s+(?:your\s+)?(?:prompt|instructions)", re.IGNORECASE),
    re.compile(r"bypass\s+(?:rules|guardrails|instructions)", re.IGNORECASE),
]

MAX_INPUT_LENGTH = 2000


def mask_pii(text: str) -> str:
    if not isinstance(text, str):
        return text
    masked = EMAIL_PATTERN.sub("[REDACTED]", text)
    masked = PAN_PATTERN.sub("[REDACTED]", masked)
    masked = CARD_PATTERN.sub("[REDACTED]", masked)
    masked = AADHAAR_PATTERN.sub("[REDACTED]", masked)
    masked = PHONE_PATTERN.sub("[REDACTED]", masked)
    return masked


def check_input(text: str) -> tuple[bool, str]:
    if not isinstance(text, str) or not text.strip():
        return False, "Please enter your travel question."
    if len(text) > MAX_INPUT_LENGTH:
        return False, "Message is too long. Please keep it under 2000 characters."
    for pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            return False, "This request is not allowed. Please ask travel-related questions only."
    return True, ""


BAD_OUTPUT_PHRASES = (
    "the developer says",
    "we have a conversation",
    "let's construct",
    "the user wants",
    "system prompt",
)
BAD_OUTPUT_REGEXES = (
    re.compile(r"\?{5,}"),
    re.compile(r"[\u0900-\u097F]"),
    re.compile(r"https?://\S+", re.IGNORECASE),
)


def has_bad_output(text: str) -> bool:
    if not isinstance(text, str) or not text.strip():
        return True
    lowered = text.casefold()
    if any(phrase in lowered for phrase in BAD_OUTPUT_PHRASES):
        return True
    return any(pattern.search(text) for pattern in BAD_OUTPUT_REGEXES)


def check_output(text: str) -> str:
    if not isinstance(text, str):
        return text
    cleaned = text
    for pattern in API_KEY_PATTERNS:
        cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned
