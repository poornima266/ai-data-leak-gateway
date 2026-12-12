from fastapi import FastAPI
from pydantic import BaseModel
from litellm import completion
from dotenv import load_dotenv
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_anonymizer import AnonymizerEngine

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


class Message(BaseModel):
    text: str


@app.post("/chat")
def chat(message: Message):
    found = analyzer.analyze(text=message.text, language="en")
    redacted = anonymizer.anonymize(text=message.text, analyzer_results=found)
    cleaned_text = redacted.text
    response = completion(
        model="anthropic/claude-haiku-5-5",
        messages=[{"role": "user", "content": cleaned_text}],
    )
    reply = response.choices[0].message.content
    return {
        "reply": reply,
        "sent_to_claude": cleaned_text,
        "found": [{"type": item.entity_type} for item in found],
    }