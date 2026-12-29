# AI Data-Leak Gateway

A privacy gateway that sits between you and an AI chat model and stops sensitive
information from ever leaving your machine. It inspects every message, redacts
secrets before they are sent, and blocks anything that matches known confidential
material.

## What it does

When you send a message to a hosted AI model like Claude or ChatGPT, your text
leaves your computer and lands on the provider's servers. If that text contains a
password, a customer's credit card, an unreleased earnings figure, or any other
secret, it has already left your control by the time it arrives.

This gateway solves that. Every message passes through it first. It decides one of
three things:

- **Allowed** , nothing sensitive found, the message goes through normally.
- **Warned** , it contains personal data or looks confidential, so the sensitive
  parts are redacted before the message is sent, then restored in the reply.
- **Blocked** , it closely matches a known secret document, so it is stopped and
  never sent at all.

It also scans uploaded documents (.pdf, .docx, .txt) paragraph by paragraph, and
logs every decision to a small dashboard.

## Why I built this

I wanted to use AI tools without quietly handing over sensitive information every
time. When you send a message to a hosted model, anything sensitive in it, a
password, a customer's details, an unreleased figure, leaves your machine along
with it.

This project is my way of preventing that: catch and redact sensitive data on my
side, before anything is sent, so secrets never leave the machine in the first place.

## How it works

Every message runs through three detectors, combined into one decision:

1. **Pattern and entity detection (Microsoft Presidio).** Finds standard personal
   data like names, emails, phone numbers, Social Security numbers, and credit cards
   (validated with the Luhn checksum). I added custom rules for things Presidio does
   not catch by default: 8-digit student IDs, API keys, and passwords.

2. **A trained text classifier.** A TF-IDF plus logistic regression model, trained
   on labeled examples, that judges whether a message "sounds" confidential even
   when it contains no obvious pattern (for example, "we are quietly acquiring the
   Dayton startup").

3. **Semantic search against known secrets (ChromaDB).** Each message is turned into
   a meaning vector with a sentence-transformer model and compared against a store of
   known confidential documents. If it is too close in meaning (cosine distance below
   a threshold), it is blocked, even if the wording is completely different.

If a message is cleared to send, any personal data in it is replaced with
placeholders like `<PASSWORD_1>` before it reaches the model. The model's reply is
then un-redacted on the way back, so the experience is seamless but the provider
never saw the real values.

## Testing (the harness)

To prove the gateway actually works, I built a test harness (`evaluate_gateway.py`)
that runs a set of labeled messages through the full decision logic and prints a
scorecard. It separates the two kinds of mistake, because for a leak-detector they
are not equally bad:

- **Leaks** , a secret that was wrongly allowed through. This is the serious failure.
- **False alarms** , a harmless message that was wrongly flagged. Annoying but safe.

On the current test set the gateway scores 18 out of 18, with zero leaks and zero
false alarms. The harness also prints each decision with a short reason, so you can
watch it work case by case rather than trusting a single number. Importantly, the
harness tests the decision only and never calls the model, so it runs instantly and
for free.

The detection logic lives in one shared module (`guard.py`) that both the live API
and the harness import, so the thing being tested is exactly the thing that runs in
production.

## Tech stack

Python, FastAPI, Microsoft Presidio, spaCy, scikit-learn, ChromaDB,
sentence-transformers, SQLite, and a React (TypeScript) frontend. Packaged with
Docker and deployed on AWS.

## Deployment

The backend is containerized with Docker and deployed on an AWS EC2 instance. To fit
a memory-heavy machine-learning app onto a free-tier server (1 GB of RAM), I made two
optimizations:

- Swapped Presidio's large language model for the small one, which cuts memory use
  sharply with little effect on detection, since secrets are caught by the regex
  rules, the classifier, and the semantic search regardless.
- Added a 4 GB swap file so the server can spill over to disk during the heavy model
  load instead of crashing.

The image is built locally, pushed to Docker Hub, and pulled onto the server, so the
small instance never has to build it. The API key is passed in at runtime and is
never baked into the image. 

## Running it locally

```bash
python -m venv venv
venv\Scripts\activate          # Windows; use source venv/bin/activate on Mac/Linux
pip install -r requirements.txt
python -m spacy download en_core_web_sm
python train_classifier.py     # builds the classifier
python build_index.py          # builds the secret-document index
uvicorn main:app --reload
```

Put your `ANTHROPIC_API_KEY` in a `.env` file first. The API then runs at
`http://127.0.0.1:8000` (visit `/docs` for a built-in test page). To run the test
harness:

```bash
python evaluate_gateway.py
```

## Challenges

The hardest part was fitting a heavy machine-learning stack (spaCy,
sentence-transformers, ChromaDB, and the libraries underneath them) onto a free-tier
server with only 1 GB of memory. My first attempts would have run out of memory on
load. I solved it by switching to the smaller language model and adding swap space,
which is a realistic constraint and a good lesson in deploying ML on limited hardware.

A smaller but important challenge was design discipline: the detection logic was
originally written twice, once for live chat and once for file scanning. Before
building the harness I pulled it into a single shared function, so the test harness
and the real API provably run the same code. 

## Limitations

The server currently runs over plain HTTP, not HTTPS, so it is a demo rather than a
production endpoint. The confidential classifier is trained on a small, synthetic
dataset, so it reflects those examples more than the full variety of real messages.
The small language model is weaker at spotting plain personal names (though emails,
phone numbers, and the other detectors still catch most leaks). Credit-card detection
only flags checksum-valid numbers. And the list of known secret documents is small
and hardcoded rather than loaded from a real source.
