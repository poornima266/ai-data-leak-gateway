from fastapi import FastAPI
from pydantic import BaseModel
from litellm import completion
from dotenv import load_dotenv
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_anonymizer import AnonymizerEngine
import joblib
import chromadb
from chromadb.utils import embedding_functions

load_dotenv()

app = FastAPI()

# Detection rules for things Presidio doesn't catch by default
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

anonymizer = AnonymizerEngine()

# trained model for confidential text that has no fixed pattern
confidential_model = joblib.load("classifier.joblib")

# Vector database of known sensitive documents
chroma = chromadb.PersistentClient(path="vector_db")
embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
sensitive_collection = chroma.get_collection("sensitive", embedding_function=embed_fn)


class Message(BaseModel):
    text: str


@app.post("/chat")
def chat(message: Message):
    # Find and redact PII
    found = analyzer.analyze(text=message.text, language="en")
    redacted = anonymizer.anonymize(text=message.text, analyzer_results=found)
    cleaned_text = redacted.text

    # Ask the trained model if it looks confidential
    is_confidential = str(confidential_model.predict([message.text])[0])

    # Check how close the message is to a known sensitive document
    match = sensitive_collection.query(query_texts=[message.text], n_results=1)
    distance = match["distances"][0][0]
    similar_to_sensitive = distance < 0.6  # smaller distance = more similar

    # Send only the cleaned version to Claude
    response = completion(
        model="anthropic/claude-haiku-5-5",
        messages=[{"role": "user", "content": cleaned_text}],
    )
    reply = response.choices[0].message.content

    return {
        "reply": reply,
        "sent_to_claude": cleaned_text,
        "confidential": is_confidential,
        "similar_to_sensitive": similar_to_sensitive,
        "nearest_distance": round(distance, 3),
        "found": [{"type": item.entity_type} for item in found],
    }