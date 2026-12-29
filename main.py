from fastapi import FastAPI, UploadFile, File
import re
from file_reader import extract_text
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from litellm import completion
from dotenv import load_dotenv
import sqlite3
from datetime import datetime
from guard import decide, restore
from fastapi import Request, HTTPException, Depends
from fastapi.staticfiles import StaticFiles
from collections import defaultdict
import time

load_dotenv()

app = FastAPI()  # creates the fastapi web application instance

# Let the web page (running on port 5173) call this API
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


class Message(BaseModel):  # pydantic validates the incoming text message
    text: str


def log_event(action, types_caught):
    db.execute(
        "INSERT INTO events VALUES (?, ?, ?)",
        (datetime.now().isoformat(), action, ",".join(types_caught)),
    )
    db.commit()

# per-IP rate limit so no one can spam the Claude API on key
RATE_LIMIT = 10     # max requests
WINDOW = 60         # per this many seconds
_recent = defaultdict(list)

def rate_limit(request: Request):
    ip = request.client.host
    now = time.time()
    _recent[ip] = [t for t in _recent[ip] if now - t < WINDOW]
    if len(_recent[ip]) >= RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Too many requests. Please slow down.")
    _recent[ip].append(now)

@app.post("/chat")
def chat(message: Message, _rl: None = Depends(rate_limit)):
    result = decide(message.text)          # the gateway's verdict
    types_caught = result["types_caught"]

    if result["action"] == "blocked":
        log_event("blocked", types_caught)
        return {
            "action": "blocked",
            "reason": "This message closely matches a known confidential document.",
            "reply": None,
        }

    cleaned_text = result["redacted"]
    mapping = result["mapping"]
    response = completion(
        model="anthropic/claude-haiku-5-5",
        messages=[{"role": "user", "content": cleaned_text}],
    )
    reply = response.choices[0].message.content
    final_reply = restore(reply, mapping)

    log_event(result["action"], types_caught)
    return {
        "action": result["action"],
        "reply": final_reply,
        "sent_to_claude": cleaned_text,
        "redacted_items": list(mapping.keys()),
    }


@app.get("/stats")
def stats():
    rows = db.execute("SELECT action, COUNT(*) FROM events GROUP BY action").fetchall()
    return {"by_action": {action: count for action, count in rows}}


#  File scanning 

def split_into_chunks(text):
    # break the document into paragraphs (split on blank lines)
    parts = re.split(r"\n\s*\n", text)
    
    chunks = [p.strip() for p in parts if p.strip()]
    # if there were no blank lines, fall back to splitting by single lines
    if len(chunks) <= 1:
        chunks = [line.strip() for line in text.split("\n") if line.strip()]
    return chunks


@app.post("/scan-file")
async def scan_file(file: UploadFile = File(...)):
    data = await file.read()
    text = extract_text(file.filename, data)
    chunks = split_into_chunks(text)

    if not chunks:
        return {"filename": file.filename, "paragraphs_scanned": 0,
                "note": "No readable text found (maybe a scanned image PDF?)."}

    counts = {"allowed": 0, "warned": 0, "blocked": 0}
    flagged = []
    all_types = set()

    for i, chunk in enumerate(chunks):
        result = decide(chunk)                 # same brain as /chat
        action = result["action"]
        types_caught = result["types_caught"]
        counts[action] += 1
        all_types.update(types_caught)
        log_event(action, types_caught)        # updates dashboard too
        if action != "allowed":
            flagged.append({
                "paragraph": i + 1,
                "action": action,
                "types": types_caught,
                "preview": result["redacted"][:200],  # redacted snippet only
            })

    return {
        "filename": file.filename,
        "paragraphs_scanned": len(chunks),
        "summary": counts,
        "types_found": sorted(all_types),
        "flagged": flagged,
    }

app.mount("/", StaticFiles(directory="frontend/dist", html=True), name="frontend")