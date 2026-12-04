"""Étape 3 : agents spécialisés + routeur.

Chaque agent a son périmètre (type de fiche), ses consignes et sa stratégie de recherche.
Le routeur choisit l'agent : d'abord par règles (identifiants), sinon en demandant au LLM.
"""
from dataclasses import dataclass

from llm import chat
from search.hybrid import extract_identifiers, hybrid_search

BASE_RULES = """Tu es un assistant qualité pour une équipe d'ingénierie spatiale.
Règles strictes :
- Réponds UNIQUEMENT à partir des fiches fournies ci-dessous.
- Cite l'identifiant de chaque fiche utilisée entre crochets, par exemple [ANO-0012].
- Si les fiches ne contiennent pas la réponse, réponds exactement :
  "Je ne trouve pas cette information dans les données."
- Réponds en français, de façon concise et structurée."""


@dataclass
class Agent:
    name: str
    doc_types: list[str] | None   # None = toutes les fiches
    description: str
    instructions: str

    def run(self, question: str, filters: dict | None = None) -> dict:
        filters = dict(filters or {})
        if self.doc_types and not filters.get("doc_type"):
            filters["doc_type"] = self.doc_types
        sources = hybrid_search(question, filters)
        if not sources:
            return {"agent": self.name, "answer": "Je ne trouve pas cette information dans les données.",
                    "sources": []}
        answer = chat(f"{BASE_RULES}\n\n{self.instructions}",
                      f"Fiches :\n\n{format_sources(sources)}\n\nQuestion : {question}")
        return {"agent": self.name, "answer": answer, "sources": sources}


def format_sources(sources: list[dict]) -> str:
    blocks = []
    for s in sources:
        meta = ", ".join(f"{k} : {s[k]}" for k in
                         ["doc_type", "date", "produit", "code_article", "reference",
                          "gravite", "probabilite", "impact", "statut"] if s.get(k))
        blocks.append(f"[{s['id']}] ({meta})\n{s['contenu']}")
    return "\n\n".join(blocks)


AGENTS = {
    "anomalies": Agent("anomalies", ["anomalie"], "anomalies, pannes, défauts, non-conformités",
                       "Pour chaque anomalie pertinente, donne le problème, la cause, l'action corrective et le statut."),
    "risques": Agent("risques", ["risque"], "risques projet ou techniques, probabilité, impact, mitigation",
                     "Pour chaque risque, donne la description, la probabilité, l'impact et la mitigation."),
    "ccb": Agent("ccb", ["ccb"], "demandes de modification, décisions du Change Control Board",
                 "Pour chaque demande, donne la modification, la décision et l'anomalie liée si elle existe."),
    "general": Agent("general", None, "question transverse ou ambiguë",
                     "La question peut porter sur plusieurs types de fiches : regroupe la réponse par type."),
}

KEYWORDS = {
    "anomalies": ["anomalie", "panne", "défaut", "defaut", "bug", "problème", "probleme", "non-conform", "cause"],
    "risques": ["risque", "mitigation", "probabilité", "impact", "menace"],
    "ccb": ["ccb", "modification", "changement", "demande", "décision", "approuv", "rejet"],
}


def route(question: str) -> str:
    """Choisit l'agent adapté à la question."""
    # 1. Règle : un identifiant de fiche désigne directement l'agent.
    ids = extract_identifiers(question)["id"]
    prefixes = {i.split("-")[0] for i in ids}
    mapping = {"ANO": "anomalies", "RSK": "risques", "CCB": "ccb"}
    if len(prefixes) == 1:
        return mapping[prefixes.pop()]
    if len(prefixes) > 1:
        return "general"

    # 2. LLM : classification contrainte.
    choices = "\n".join(f"- {n} : {a.description}" for n, a in AGENTS.items())
    try:
        out = chat("Tu es un routeur. Réponds par un seul mot parmi : anomalies, risques, ccb, general.",
                   f"Agents disponibles :\n{choices}\n\nQuestion : {question}\n\nAgent :").lower()
        for name in AGENTS:
            if name in out:
                return name
    except Exception:
        pass

    # 3. Repli : mots-clés.
    q = question.lower()
    hits = {n: sum(w in q for w in ws) for n, ws in KEYWORDS.items()}
    best = max(hits, key=hits.get)
    return best if hits[best] > 0 else "general"


def ask(question: str, agent: str = "auto", filters: dict | None = None) -> dict:
    """Point d'entrée unique utilisé par l'interface et l'évaluation."""
    name = route(question) if agent == "auto" else agent
    return AGENTS[name].run(question, filters)


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "Quelles anomalies sont liées aux radiations ?"
    r = ask(q)
    print(f"Agent : {r['agent']}\n\n{r['answer']}\n\nSources : {[s['id'] for s in r['sources']]}")
