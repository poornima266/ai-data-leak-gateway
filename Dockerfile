FROM python:3.12-slim

# Build tools some Python packages need
RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install dependencies first (so Docker can cache this layer)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# The small language model Presidio uses
RUN python -m spacy download en_core_web_sm

COPY . .

# Rebuild the classifier and the vector index inside the image,
# so their versions always match this container 
RUN python train_classifier.py
RUN python build_index.py

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]