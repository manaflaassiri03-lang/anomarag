"""Étape 1 : indexation des fiches dans Elasticsearch (texte + vecteurs + champs structurés).

Usage : python -m ingestion.index_data
"""
import json
from pathlib import Path

from elasticsearch import Elasticsearch, helpers

from config import ES_URL, ES_INDEX
from llm import embed

DATA = Path(__file__).resolve().parent.parent / "data"
FILES = ["anomalies.json", "risques.json", "ccb.json"]

# Champs texte qui composent le contenu recherché, selon le type de fiche
TEXT_FIELDS = {
    "anomalie": ["titre", "description", "cause", "action_corrective"],
    "risque": ["titre", "description", "mitigation"],
    "ccb": ["titre", "description", "justification"],
}
LABELS = {"titre": "Titre", "description": "Description", "cause": "Cause",
          "action_corrective": "Action corrective", "mitigation": "Mitigation",
          "justification": "Justification"}


def build_content(doc: dict) -> str:
    """Texte complet d'une fiche. Les fiches sont courtes : une fiche = un chunk."""
    return "\n".join(f"{LABELS[f]} : {doc[f]}" for f in TEXT_FIELDS[doc["doc_type"]])


def mapping(dims: int) -> dict:
    kw = {"type": "keyword"}
    return {
        "properties": {
            "id": kw, "doc_type": kw, "produit": kw, "code_article": kw, "reference": kw,
            "gravite": kw, "statut": kw, "probabilite": kw, "impact": kw, "anomalie_liee": kw,
            "date": {"type": "date"},
            "titre": {"type": "text", "analyzer": "french"},
            "contenu": {"type": "text", "analyzer": "french"},
            "vecteur": {"type": "dense_vector", "dims": dims, "index": True, "similarity": "cosine"},
        }
    }


def load_docs() -> list[dict]:
    docs = []
    for f in FILES:
        docs += json.loads((DATA / f).read_text(encoding="utf-8"))
    for d in docs:
        d.pop("template", None)          # champ interne au générateur
        d["contenu"] = build_content(d)
    return docs


def main(batch_size: int = 16):
    es = Elasticsearch(ES_URL)
    docs = load_docs()
    print(f"{len(docs)} fiches chargées, calcul des embeddings…")

    for i in range(0, len(docs), batch_size):
        batch = docs[i:i + batch_size]
        for d, v in zip(batch, embed([d["contenu"] for d in batch])):
            d["vecteur"] = v
        print(f"  {min(i + batch_size, len(docs))}/{len(docs)}")

    if es.indices.exists(index=ES_INDEX):
        es.indices.delete(index=ES_INDEX)
    es.indices.create(index=ES_INDEX, mappings=mapping(len(docs[0]["vecteur"])))

    helpers.bulk(es, ({"_index": ES_INDEX, "_id": d["id"], "_source": d} for d in docs))
    es.indices.refresh(index=ES_INDEX)
    print(f"Index '{ES_INDEX}' créé : {es.count(index=ES_INDEX)['count']} documents.")


if __name__ == "__main__":
    main()
