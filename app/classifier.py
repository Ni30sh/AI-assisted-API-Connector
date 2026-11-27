from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


_EXAMPLES = {
    "authentication": [
        "HTTP 401 unauthorized invalid API token",
        "HTTP 403 forbidden credentials rejected",
        "authentication failed missing bearer token",
        "invalid username or password access denied",
        "API key is not authorized",
        "permission denied due to invalid credentials",
    ],
    "rate_limit": [
        "HTTP 429 too many requests rate limit exceeded",
        "request quota exceeded retry after limit",
        "API throttled because of request rate",
        "too many calls try again later",
        "rate limit reached for this account",
        "service returned throttling response",
    ],
    "timeout": [
        "request timed out while connecting to API",
        "connection timeout after waiting",
        "read timeout from remote server",
        "upstream request exceeded time limit",
        "network operation timed out",
        "API did not respond before deadline",
    ],
    "schema_error": [
        "invalid JSON response could not parse records",
        "response schema is missing required fields",
        "unexpected payload format from API",
        "mapping refers to unknown source field",
        "record validation failed due to malformed data",
        "server returned an unsupported response structure",
    ],
}

_PIPELINE = Pipeline(
    [
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True)),
        ("classifier", LogisticRegression(max_iter=1000, random_state=0)),
    ]
)
_TEXTS = [text for examples in _EXAMPLES.values() for text in examples]
_LABELS = [label for label, examples in _EXAMPLES.items() for _ in examples]
_PIPELINE.fit(_TEXTS, _LABELS)


def classify_error(message: str) -> str:
    """Classify a connector error using the locally trained text model."""
    return str(_PIPELINE.predict([message])[0])
