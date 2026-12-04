"""Étape 2 : recherche hybride = mots-clés (BM25) + sémantique (vecteurs) + filtres + identifiants exacts.

La fusion BM25/vecteurs est faite en Python par Reciprocal Rank Fusion (RRF),
car le RRF natif d'Elasticsearch n'est pas disponible dans toutes les licences.
"""
import re

from elasticsearch import Elasticsearch

from config import ES_URL, ES_INDEX, TOP_K
from llm import embed

# Identifiants reconnus dans une question : fiches, codes article, références
ID_PATTERN = re.compile(r"\b(?:ANO|RSK|CCB)-\d{4}\b", re.I)
CODE_PATTERN = re.compile(r"\bART-\d{5}\b", re.I)
REF_PATTERN = re.compile(r"\bREF-[A-Z]{2}-\d{3}\b", re.I)

_es = None


def get_es() -> Elasticsearch:
    global _es
    if _es is None:
        _es = Elasticsearch(ES_URL)
    return _es


def extract_identifiers(question: str) -> dict:
    """Repère les identifiants exacts : ils se cherchent mal avec des embeddings."""
    return {
        "id": [m.upper() for m in ID_PATTERN.findall(question)],
        "code_article": [m.upper() for m in CODE_PATTERN.findall(question)],
        "reference": [m.upper() for m in REF_PATTERN.findall(question)],
    }


def build_filters(filters: dict | None) -> list[dict]:
    """Transforme {"produit": "TTC-Nano", "doc_type": ["anomalie"], ...} en filtres Elasticsearch."""
    clauses = []
    for field, value in (filters or {}).items():
        if value in (None, "", [], "Tous"):
            continue
        clauses.append({"terms": {field: value}} if isinstance(value, list) else {"term": {field: value}})
    return clauses


def bm25_search(question: str, filters: list, k: int) -> list[dict]:
    res = get_es().search(index=ES_INDEX, size=k, source_excludes=["vecteur"], query={
        "bool": {"must": {"multi_match": {"query": question, "fields": ["titre^2", "contenu"]}},
                 "filter": filters}})
    return res["hits"]["hits"]


def vector_search(question: str, filters: list, k: int) -> list[dict]:
    vec = embed([question])[0]
    res = get_es().search(index=ES_INDEX, size=k, source_excludes=["vecteur"], knn={
        "field": "vecteur", "query_vector": vec, "k": k,
        "num_candidates": max(50, 10 * k), "filter": filters})
    return res["hits"]["hits"]


def exact_search(ids: dict, filters: list, k: int = 50) -> list[dict]:
    """Recherche exacte sur id / code article / référence (champs keyword)."""
    should = [{"terms": {f: v}} for f, v in ids.items() if v]
    if not should:
        return []
    res = get_es().search(index=ES_INDEX, size=k, source_excludes=["vecteur"], query={
        "bool": {"should": should, "minimum_should_match": 1, "filter": filters}})
    return res["hits"]["hits"]


def rrf(result_lists: list[list[dict]], k: int = 60) -> list[dict]:
    """Reciprocal Rank Fusion : score = somme de 1 / (k + rang) sur chaque liste."""
    scores, docs = {}, {}
    for results in result_lists:
        for rank, hit in enumerate(results, start=1):
            scores[hit["_id"]] = scores.get(hit["_id"], 0.0) + 1.0 / (k + rank)
            docs[hit["_id"]] = hit
    ranked = sorted(scores, key=scores.get, reverse=True)
    return [{**docs[i]["_source"], "score": round(scores[i], 4)} for i in ranked]


def hybrid_search(question: str, filters: dict | None = None, k: int = TOP_K) -> list[dict]:
    """Point d'entrée : renvoie les k fiches les plus pertinentes (dict sans vecteur)."""
    f = build_filters(filters)
    ids = extract_identifiers(question)
    exact = [{**h["_source"], "score": 1.0} for h in exact_search(ids, f)]

    # Question sur une fiche précise (ex. "cause de ANO-0007") : la correspondance exacte suffit.
    if ids["id"] and exact:
        return exact[:k]

    fused = rrf([bm25_search(question, f, 3 * k), vector_search(question, f, 3 * k)])

    # Correspondances exactes (code article, référence) en premier, puis le reste sans doublons.
    seen, out = set(), []
    for doc in exact + fused:
        if doc["id"] not in seen:
            seen.add(doc["id"])
            out.append(doc)
    # Si un code article est demandé, on garde toutes les fiches exactes (liste complète).
    return out[:min(max(k, len(exact)), 15)]
