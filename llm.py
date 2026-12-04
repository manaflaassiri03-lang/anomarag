"""Accès au LLM et au modèle d'embeddings via Ollama (modèles locaux, aucune donnée ne sort)."""
import requests

from config import OLLAMA_URL, LLM_MODEL, EMBED_MODEL


def embed(texts: list[str]) -> list[list[float]]:
    """Transforme une liste de textes en vecteurs."""
    r = requests.post(f"{OLLAMA_URL}/api/embed",
                      json={"model": EMBED_MODEL, "input": texts}, timeout=300)
    r.raise_for_status()
    return r.json()["embeddings"]


def chat(system: str, user: str, temperature: float = 0.0, model: str = LLM_MODEL) -> str:
    """Envoie un prompt au LLM et renvoie sa réponse texte."""
    r = requests.post(f"{OLLAMA_URL}/api/chat", json={
        "model": model,
        "stream": False,
        "options": {"temperature": temperature},
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
    }, timeout=600)
    r.raise_for_status()
    return r.json()["message"]["content"].strip()
