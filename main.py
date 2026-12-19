from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from litellm import completion
from dotenv import load_dotenv
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
import joblib
import chromadb
from chromadb.utils import embedding_functions
import sqlite3
from datetime import datetime

load_dotenv()

app = FastAPI()

# Let the web page (which will run on port 5173) call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# A tiny log database (SQLite)
db = sqlite3.connect("logs.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS events (time TEXT, action TEXT, types TEXT)")
db.commit()

# Detection rules 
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

analyzer = AnalyzerEngine()
analyzer.registry.add_recognizer(student_id_rule)
analyzer.registry.add_recognizer(api_key_rule)
analyzer.registry.add_recognizer(password_rule)

confidential_model = joblib.load("classifier.joblib")

chroma = chromadb.PersistentClient(path="vector_db")
embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
sensitive_collection = chroma.get_collection("sensitive", embedding_function=embed_fn)


class Message(BaseModel):
    text: str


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


def log_event(action, types_caught):
    db.execute(
        "INSERT INTO events VALUES (?, ?, ?)",
        (datetime.now().isoformat(), action, ",".join(types_caught)),
    )
    db.commit()


@app.post("/chat")
def chat(message: Message):
    found = analyzer.analyze(text=message.text, language="en")
    types_caught = sorted(set(item.entity_type for item in found))
    is_confidential = str(confidential_model.predict([message.text])[0]) == "confidential"
    match = sensitive_collection.query(query_texts=[message.text], n_results=1)
    distance = match["distances"][0][0]
    similar_to_sensitive = distance < 0.6

    if similar_to_sensitive:
        log_event("blocked", types_caught)
        return {
            "action": "blocked",
            "reason": "This message closely matches a known confidential document.",
            "reply": None,
        }

    action = "warned" if is_confidential else "allowed"
    cleaned_text, mapping = redact(message.text, found)
    response = completion(
        model="anthropic/claude-haiku-5-5",
        messages=[{"role": "user", "content": cleaned_text}],
    )
    reply = response.choices[0].message.content
    final_reply = restore(reply, mapping)

    log_event(action, types_caught)
    return {
        "action": action,
        "reply": final_reply,
        "sent_to_claude": cleaned_text,
        "redacted_items": list(mapping.keys()),
    }


@app.get("/stats")
def stats():
    rows = db.execute("SELECT action, COUNT(*) FROM events GROUP BY action").fetchall()
    return {"by_action": {action: count for action, count in rows}}