"""Configuration centrale du projet (modifiable par variables d'environnement)."""
import os

ES_URL = os.getenv("ES_URL", "http://localhost:9200")
ES_INDEX = os.getenv("ES_INDEX", "anomarag")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "llama3.2:3b")   # ou "mistral" si ta machine est puissante
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")    # embeddings multilingues (bon en français)

TOP_K = int(os.getenv("TOP_K", "5"))
