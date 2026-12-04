"""Étape 5b : indicateur de qualité.

- Recherche : Hit@5 (au moins une bonne fiche dans le top 5), MRR (rang de la 1re bonne fiche),
  Rappel@15 pour les questions par code article.
- Génération : taux d'hallucinations jugé par un LLM (LLM-as-a-judge) et taux de refus hors sujet.

Usage : python -m eval.run_eval [--no-llm]
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from agents.agents import ask, format_sources
from llm import chat
from search.hybrid import hybrid_search

ROOT = Path(__file__).resolve().parent.parent
REFUS = "je ne trouve pas"

JUDGE = """Tu es un évaluateur strict. On te donne des fiches sources et une réponse.
Chaque affirmation de la réponse est-elle justifiée par les fiches ?
Réponds par un seul mot : OUI si tout est justifié, NON si au moins une affirmation est inventée."""


def retrieval_metrics(questions):
    rows = []
    for q in questions:
        if q["type"] == "hors_sujet":
            continue
        ids = [d["id"] for d in hybrid_search(q["question"], k=5)]
        expected = set(q["attendus"])
        rank = next((i for i, d in enumerate(ids, 1) if d in expected), None)
        row = {"type": q["type"], "hit@5": int(rank is not None and rank <= 5), "rr": 1 / rank if rank else 0.0}
        if q["type"] == "code_article":
            row["rappel"] = len(expected & set(ids)) / len(expected)
        rows.append(row)
    return rows


def generation_metrics(questions):
    halluc, refus_ok, n_ans, n_off = 0, 0, 0, 0
    for q in questions:
        r = ask(q["question"])
        refused = REFUS in r["answer"].lower()
        if q["type"] == "hors_sujet":
            n_off += 1
            refus_ok += refused
        elif not refused and r["sources"]:
            n_ans += 1
            verdict = chat(JUDGE, f"Fiches :\n{format_sources(r['sources'])}\n\nRéponse :\n{r['answer']}")
            halluc += verdict.strip().upper().startswith("NON")
        print(f"  [{r['agent']}] {q['question'][:60]}")
    return {"taux_hallucination": round(halluc / max(n_ans, 1), 3),
            "taux_refus_hors_sujet": round(refus_ok / max(n_off, 1), 3)}


def mean(values):
    values = list(values)
    return round(sum(values) / len(values), 3) if values else None


def main():
    questions = json.loads((ROOT / "eval/questions.json").read_text(encoding="utf-8"))
    rows = retrieval_metrics(questions)
    results = {"date": datetime.now().isoformat(timespec="minutes"), "recherche": {}}
    for t in sorted({r["type"] for r in rows}) + ["global"]:
        sub = [r for r in rows if t == "global" or r["type"] == t]
        results["recherche"][t] = {"hit@5": mean(r["hit@5"] for r in sub), "mrr": mean(r["rr"] for r in sub)}
        if t == "code_article":
            results["recherche"][t]["rappel"] = mean(r["rappel"] for r in sub)

    if "--no-llm" not in sys.argv:
        print("Évaluation de la génération (peut prendre quelques minutes)…")
        results["generation"] = generation_metrics(questions)

    (ROOT / "eval/results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
