from fastapi import FastAPI
from pydantic import BaseModel
from litellm import completion
from dotenv import load_dotenv

load_dotenv()  

app = FastAPI()

class Message(BaseModel):
    text: str

@app.post("/chat")
def chat(message: Message):
    response = completion(
       model="anthropic/claude-haiku-5-5",
       messages=[{"role": "user", "content": message.text}],
    )
    reply = response.choices[0].message.content
    return {"reply": reply}
