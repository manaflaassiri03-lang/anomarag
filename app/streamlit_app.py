"""Étape 4 : interface utilisateur (Streamlit).

Lancement : streamlit run app/streamlit_app.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from agents.agents import AGENTS, ask  # noqa: E402

st.set_page_config(page_title="AnomaRAG", page_icon="🛰️", layout="wide")
st.title("🛰️ AnomaRAG")
st.caption("Recherche augmentée (RAG) dans les anomalies, risques et décisions CCB")

with st.sidebar:
    st.header("Agent")
    agent = st.radio("Agent à utiliser", ["auto"] + list(AGENTS),
                     help="« auto » laisse le routeur choisir l'agent adapté à la question.")
    st.header("Filtres")
    produit = st.selectbox("Produit", ["Tous", "TTC-Nano", "TTC-Micro", "Modem-S", "Antenne-X"])
    gravite = st.multiselect("Gravité (anomalies)", ["mineure", "majeure", "critique"])
    statut = st.multiselect("Statut", ["ouverte", "en cours", "clôturée", "ouvert", "maîtrisé", "clos",
                                       "approuvée", "rejetée", "en attente"])
    code = st.text_input("Code article (ex. ART-12345)").strip().upper()

filters = {"produit": produit, "gravite": gravite, "statut": statut, "code_article": code}

if "history" not in st.session_state:
    st.session_state.history = []

question = st.chat_input("Pose ta question, ex. « Quelles anomalies critiques sont liées aux radiations ? »")
if question:
    with st.spinner("Recherche et génération de la réponse…"):
        try:
            result = ask(question, agent, filters)
        except Exception as e:  # services non démarrés, modèle absent…
            result = {"agent": agent, "answer": f"⚠️ Erreur : {e}", "sources": []}
    st.session_state.history.append((question, result))

for q, r in reversed(st.session_state.history):
    with st.chat_message("user"):
        st.write(q)
    with st.chat_message("assistant"):
        st.markdown(f"**Agent : `{r['agent']}`**\n\n{r['answer']}")
        if r["sources"]:
            with st.expander(f"📄 {len(r['sources'])} sources"):
                for s in r["sources"]:
                    st.markdown(f"**[{s['id']}] {s['titre']}** — {s['produit']} · {s['code_article']} · "
                                f"{s['reference']} · {s['date']} · statut : {s['statut']}")
                    st.text(s["contenu"])
