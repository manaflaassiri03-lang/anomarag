"""Étape 5a : construit le jeu de questions de référence à partir des données.

Usage : python -m eval.make_questions   → eval/questions.json
"""
import json
import random
from collections import defaultdict
from pathlib import Path

from data.generate_data import ANOMALY_TEMPLATES

random.seed(0)
ROOT = Path(__file__).resolve().parent.parent


def main():
    anomalies = json.loads((ROOT / "data/anomalies.json").read_text(encoding="utf-8"))
    questions = []

    # 1. Questions sur une fiche précise (identifiant exact)
    for a in random.sample(anomalies, 10):
        questions.append({"type": "identifiant", "question": f"Quelle est la cause de l'anomalie {a['id']} ?",
                          "attendus": [a["id"]]})

    # 2. Questions par code article (recherche structurée)
    par_code = defaultdict(list)
    for a in anomalies:
        par_code[a["code_article"]].append(a["id"])
    for code in random.sample(sorted(par_code), 8):
        questions.append({"type": "code_article", "question": f"Quelles anomalies concernent le code article {code} ?",
                          "attendus": par_code[code]})

    # 3. Questions sémantiques reformulées (aucun mot-clé exact)
    par_template = defaultdict(list)
    for a in anomalies:
        par_template[a["template"]].append(a["id"])
    for t, tpl in enumerate(ANOMALY_TEMPLATES):
        questions.append({"type": "semantique", "question": tpl[4], "attendus": par_template[t]})

    # 4. Questions hors sujet : le système doit refuser de répondre
    for q in ["Quel est le chiffre d'affaires de l'entreprise en 2025 ?",
              "Qui a gagné la Coupe du monde de football 2018 ?",
              "Quelle est la procédure de congés payés ?"]:
        questions.append({"type": "hors_sujet", "question": q, "attendus": []})

    (ROOT / "eval/questions.json").write_text(json.dumps(questions, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(questions)} questions écrites dans eval/questions.json")


if __name__ == "__main__":
    main()
