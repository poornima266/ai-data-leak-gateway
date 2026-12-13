import chromadb
from chromadb.utils import embedding_functions
from sensitive_docs import SENSITIVE_DOCS

# A vector database saved in a local folder
client = chromadb.PersistentClient(path="vector_db")

# sentence transformers turns text into meaning numbers
embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)

# Start the collection fresh each run
try:
    client.delete_collection("sensitive")
except Exception:
    pass

collection = client.create_collection(
    "sensitive",
    embedding_function=embed_fn,
    metadata={"hnsw:space": "cosine"},  # compare by meaning
)

collection.add(
    documents=SENSITIVE_DOCS,
    ids=[f"doc{i}" for i in range(len(SENSITIVE_DOCS))],
)
print(f"Indexed {len(SENSITIVE_DOCS)} sensitive documents")