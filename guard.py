from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
import joblib
import chromadb
from chromadb.utils import embedding_functions
from presidio_analyzer.nlp_engine import NlpEngineProvider

# Extra detection rules (things Presidio doesn't catch on its own) 
student_id_rule = PatternRecognizer(
    supported_entity="STUDENT_ID",
    patterns=[Pattern(name="student_id", regex=r"\b\d{8}\b", score=0.95)],
)
api_key_rule = PatternRecognizer(
    supported_entity="API_KEY",
    patterns=[Pattern(name="api_key", regex=r"\bsk-[A-Za-z0-9\-]{10,}\b", score=0.9)],
)
password_rule = PatternRecognizer(
    supported_entity="PASSWORD",
    patterns=[Pattern(name="password", regex=r"(?i)password\s*(?:is|:|=)\s*\S+", score=0.8)],
)

nlp_engine = NlpEngineProvider(nlp_configuration={
    "nlp_engine_name": "spacy",
    "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
}).create_engine()

analyzer = AnalyzerEngine(nlp_engine=nlp_engine)
analyzer.registry.add_recognizer(student_id_rule)
analyzer.registry.add_recognizer(api_key_rule)
analyzer.registry.add_recognizer(password_rule)

ENTITIES = [
    "STUDENT_ID", "API_KEY", "PASSWORD",
    "PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER",
    "CREDIT_CARD", "US_SSN", "US_BANK_NUMBER", "IBAN_CODE",
]

# The trained confidential/safe classifier
confidential_model = joblib.load("classifier.joblib")

# The vector database of known secret documents
chroma = chromadb.PersistentClient(path="vector_db")
embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
sensitive_collection = chroma.get_collection("sensitive", embedding_function=embed_fn)

# How close a message must be to a known secret (by meaning) to be blocked
SIMILARITY_THRESHOLD = 0.6


def redact(text, results):
    chosen = []
    for r in sorted(results, key=lambda x: x.score, reverse=True):
        if not any(r.start < c.end and c.start < r.end for c in chosen):
            chosen.append(r)
    chosen.sort(key=lambda r: r.start, reverse=True)
    mapping = {}
    counts = {}
    redacted = text
    for r in chosen:
        original = text[r.start:r.end]
        counts[r.entity_type] = counts.get(r.entity_type, 0) + 1
        placeholder = f"<{r.entity_type}_{counts[r.entity_type]}>"
        mapping[placeholder] = original
        redacted = redacted[:r.start] + placeholder + redacted[r.end:]
    return redacted, mapping


def restore(text, mapping):
    for placeholder, original in mapping.items():
        text = text.replace(placeholder, original)
    return text


def decide(text):
    """Look at one piece of text and decide what to do with it.
    Returns a dict describing the decision. Does NOT call any LLM."""
    found = analyzer.analyze(text=text, language="en", entities=ENTITIES)
    types_caught = sorted(set(item.entity_type for item in found))
    is_confidential = str(confidential_model.predict([text])[0]) == "confidential"

    match = sensitive_collection.query(query_texts=[text], n_results=1)
    distance = match["distances"][0][0]
    similar_to_sensitive = distance < SIMILARITY_THRESHOLD

    if similar_to_sensitive:
        action = "blocked"
    elif is_confidential or types_caught:
        action = "warned"
    else:
        action = "allowed"

    redacted, mapping = redact(text, found)
    return {
        "action": action,
        "types_caught": types_caught,
        "is_confidential": is_confidential,
        "distance": distance,
        "redacted": redacted,
        "mapping": mapping,
    }