from fastapi import FastAPI
from pydantic import BaseModel
from litellm import completion
from dotenv import load_dotenv
from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine

load_dotenv()  # reads secret key from the .env file

app = FastAPI()

analyzer = AnalyzerEngine()      #finds personal data
anonymizer = AnonymizerEngine()  # replaces it with placeholders


class Message(BaseModel):
    text: str


@app.post("/chat")
def chat(message: Message):
    # Find any personal data in the message
    found = analyzer.analyze(text=message.text, language="en")

    # Replace each piece with a placeholder
    redacted = anonymizer.anonymize(text=message.text, analyzer_results=found)
    cleaned_text = redacted.text

    # Send only the cleaned version to Claude
    response = completion(
        model="anthropic/claude-haiku-5-5",
        messages=[{"role": "user", "content": cleaned_text}],
    )
    reply = response.choices[0].message.content

    # Return the reply, plus what it caught
    return {
        "reply": reply,
        "sent_to_claude": cleaned_text,
        "found": [{"type": item.entity_type} for item in found],
    }