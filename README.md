# 🛰️ AnomaRAG

**Assistant RAG multi-agents pour interroger en langage naturel des fiches qualité : anomalies, risques et décisions CCB.**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Elasticsearch](https://img.shields.io/badge/Elasticsearch-8.15-005571?logo=elasticsearch&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-LLM%20local-000000?logo=ollama&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-UI-FF4B4B?logo=streamlit&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

![Interface AnomaRAG](docs/screenshot.png)

---

## Sommaire

1. [Contexte et objectif](#1-contexte-et-objectif)
2. [Fonctionnalités](#2-fonctionnalités)
3. [Architecture](#3-architecture)
4. [Fonctionnement détaillé](#4-fonctionnement-détaillé)
5. [Stack technique](#5-stack-technique)
6. [Structure du projet](#6-structure-du-projet)
7. [Installation et lancement](#7-installation-et-lancement)
8. [Utilisation](#8-utilisation)
9. [Évaluation](#9-évaluation)
10. [Choix techniques](#10-choix-techniques)
11. [Limites et pistes d'amélioration](#11-limites-et-pistes-damélioration)
12. [Auteur](#12-auteur)

---

## 1. Contexte et objectif

Dans l'industrie, et en particulier dans le spatial et la défense, les équipes accumulent pendant des années des milliers de fiches :

- **Anomalies** : un problème constaté sur un équipement, sa cause et l'action corrective.
- **Risques** : ce qui pourrait compromettre un projet, sa probabilité, son impact et sa mitigation.
- **Demandes CCB** (*Change Control Board*) : les modifications proposées et la décision du comité.

Ces informations sont précieuses, mais **difficiles à retrouver** : elles sont dispersées sur des serveurs, et la recherche par mots-clés rate les formulations différentes.

**AnomaRAG** répond à ce problème. Un ingénieur pose une question en français, par exemple *« Avons-nous déjà eu des problèmes de radiations sur un FPGA ? »*, et obtient une réponse rédigée, **fondée uniquement sur les fiches existantes** et **citant ses sources**.

> Les données du projet sont **synthétiques** : 270 fiches réalistes générées par `data/generate_data.py`, sur 4 produits fictifs d'équipements de télécommunication spatiale.

---

## 2. Fonctionnalités

| Fonctionnalité | Description |
|---|---|
| 🔎 **Recherche hybride** | Combine la recherche par mots-clés (BM25, analyseur français) et la recherche sémantique (vecteurs), fusionnées par *Reciprocal Rank Fusion* |
| 🎯 **Recherche exacte** | Reconnaît automatiquement les identifiants (`ANO-0007`), codes article (`ART-12345`) et références (`REF-TN-042`) |
| 🧩 **Filtres** | Produit, gravité, statut, code article |
| 🤖 **Agents spécialisés** | Un agent par type de fiche (anomalies, risques, CCB) et un agent général, chacun avec ses consignes |
| 🧭 **Routeur** | Choisit l'agent adapté : règles sur les identifiants, puis classification par le LLM, puis mots-clés en secours |
| 📚 **Réponses sourcées** | Chaque réponse cite les fiches utilisées, par exemple `[ANO-0012]` |
| 🚫 **Anti-hallucination** | Le modèle répond « Je ne trouve pas cette information dans les données » si la réponse n'est pas dans les fiches |
| 🔒 **100 % local** | LLM et embeddings exécutés via Ollama : aucune donnée ne quitte la machine |
| 📊 **Évaluation** | Hit@5, MRR, rappel, taux d'hallucinations (*LLM-as-a-judge*) et taux de refus hors sujet |
| 🐳 **Déploiement Docker** | Elasticsearch, Ollama et l'application démarrent avec une seule commande |

---

## 3. Architecture

```mermaid
flowchart TD
    Q[Question de l'utilisateur] --> R{Routeur}
    R -->|anomalies| A1[Agent Anomalies]
    R -->|risques| A2[Agent Risques]
    R -->|ccb| A3[Agent CCB]
    R -->|general| A4[Agent Général]
    A1 & A2 & A3 & A4 --> S

    subgraph ES[Elasticsearch · 270 fiches]
        S[Recherche] --> E1[Identifiant exact<br/>champs keyword]
        S --> E2[Mots-clés<br/>BM25 français]
        S --> E3[Sens<br/>kNN sur vecteurs bge-m3]
    end

    E1 & E2 & E3 --> F[Fusion RRF<br/>top 5 fiches]
    F --> L[LLM local<br/>Llama 3.2 via Ollama]
    L --> O[Réponse + sources citées]
    O --> UI[Interface Streamlit]
```

**Indexation (une seule fois) :**

```mermaid
flowchart LR
    D[data/*.json<br/>270 fiches] --> C[Construction du texte<br/>titre, description, cause...]
    C --> V[Embeddings<br/>bge-m3 via Ollama]
    V --> I[(Index Elasticsearch<br/>texte + vecteurs + métadonnées)]
```

---

## 4. Fonctionnement détaillé

Exemple avec la question **« Y a-t-il eu des problèmes liés aux radiations sur le FPGA ? »**

**Étape 1 : routage** (`agents/agents.py`)
Le routeur cherche d'abord un identifiant dans la question. S'il n'en trouve pas, il demande au LLM de classer la question. Ici, il choisit l'agent **anomalies**, qui ne cherchera que dans les fiches d'anomalies.

**Étape 2 : recherche hybride** (`search/hybrid.py`)
Trois recherches sont lancées dans Elasticsearch :
- **Identifiant exact** : aucun ici.
- **BM25** : trouve les fiches contenant « FPGA ».
- **Vecteurs** : trouve la fiche *« Basculement SEU dans le FPGA… essais sous faisceau de protons »*, même si le mot « radiations » n'y apparaît pas, car le sens est proche.

**Étape 3 : fusion RRF**
Les classements sont combinés : une fiche bien classée par plusieurs méthodes remonte. On garde les **5 meilleures**.

**Étape 4 : génération** (`llm.py`)
Le LLM reçoit les 5 fiches et des consignes strictes :
- répondre **uniquement** à partir des fiches ;
- **citer** chaque fiche utilisée ;
- répondre « Je ne trouve pas… » si l'information est absente.

**Étape 5 : affichage** (`app/streamlit_app.py`)
L'interface affiche la réponse, l'agent utilisé et les fiches sources dépliables.

---

## 5. Stack technique

| Composant | Technologie | Rôle |
|---|---|---|
| Langage | Python 3.11 | Tout le code applicatif |
| Moteur de recherche | Elasticsearch 8.15 | Index texte (BM25), vecteurs (kNN `dense_vector`), filtres |
| LLM | Llama 3.2 3B via Ollama | Génération des réponses, routage, évaluation |
| Embeddings | bge-m3 via Ollama | Vecteurs multilingues de 1 024 dimensions (bon en français) |
| Interface | Streamlit | Chat, filtres, choix de l'agent, sources |
| Déploiement | Docker Compose | 3 services : elasticsearch, ollama, app |

---

## 6. Structure du projet

```
anomarag/
├── config.py               # Configuration (URL, modèles, top-k) via variables d'environnement
├── llm.py                  # Appels à Ollama : embeddings et chat
├── data/
│   ├── generate_data.py    # Génération des 270 fiches synthétiques
│   ├── anomalies.json      # 150 anomalies
│   ├── risques.json        # 60 risques
│   └── ccb.json            # 60 demandes CCB
├── ingestion/
│   └── index_data.py       # Création de l'index, embeddings, indexation en masse
├── search/
│   └── hybrid.py           # Recherche exacte + BM25 + kNN, filtres, fusion RRF
├── agents/
│   └── agents.py           # Agents spécialisés, prompts, routeur
├── app/
│   └── streamlit_app.py    # Interface utilisateur
├── eval/
│   ├── make_questions.py   # Construction des 31 questions de référence
│   ├── questions.json
│   └── run_eval.py         # Métriques de recherche et de génération
├── docs/
│   └── screenshot.png
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

---

## 7. Installation et lancement

### Prérequis

- **Docker Desktop**, avec au moins 8 Go de RAM alloués
- Environ 10 Go d'espace disque (images Docker et modèles)
- *Optionnel* : [Ollama](https://ollama.com) installé sur la machine, pour profiter du GPU

### Option A : tout dans Docker (le plus simple)

```bash
# 1. Cloner le projet
git clone https://github.com/manaflaassiri03-lang/anomarag.git
cd anomarag

# 2. Démarrer Elasticsearch, Ollama et l'application
docker compose up -d --build

# 3. Télécharger les modèles (une seule fois, environ 3,2 Go)
docker compose exec ollama ollama pull llama3.2:3b
docker compose exec ollama ollama pull bge-m3

# 4. Indexer les 270 fiches
docker compose exec app python -m ingestion.index_data
```

L'interface est ensuite disponible sur **http://localhost:8501**.

### Option B : avec Ollama installé sur la machine (plus rapide grâce au GPU)

```bash
# 1. Télécharger les modèles avec l'Ollama local
ollama pull llama3.2:3b
ollama pull bge-m3

# 2. Indiquer à l'application d'utiliser l'Ollama de la machine
echo "OLLAMA_URL=http://host.docker.internal:11434" > .env

# 3. Démarrer les services (l'application utilisera l'Ollama de la machine)
docker compose up -d --build

# 4. Indexer les données
docker compose exec app python -m ingestion.index_data
```

### Changer de modèle

```bash
# Exemple avec Mistral 7B (plus précis, plus lourd)
ollama pull mistral
LLM_MODEL=mistral docker compose up -d app
```

Sous Windows PowerShell, ajoute plutôt `LLM_MODEL=mistral` dans le fichier `.env`.

---

## 8. Utilisation

### Exemples de questions

| Question | Ce qui est testé | Comportement attendu |
|---|---|---|
| *Y a-t-il eu des problèmes liés aux radiations sur le FPGA ?* | Recherche sémantique | Fiches « Basculement SEU dans le FPGA » |
| *Quelle est la cause de l'anomalie ANO-0007 ?* | Identifiant exact | Une seule fiche : ANO-0007 |
| *Quelles anomalies concernent le code article ART-xxxxx ?* | Recherche structurée | Toutes les fiches de ce code |
| *Quels risques pèsent sur l'approvisionnement ?* | Routage vers l'agent risques | Risques fournisseur et obsolescence |
| *Quelles modifications le CCB a-t-il rejetées ?* | Routage vers l'agent CCB | Demandes au statut « rejetée » |
| *Quel est le chiffre d'affaires 2025 ?* | Refus hors sujet | « Je ne trouve pas cette information dans les données. » |

### Filtres

La barre latérale permet de restreindre la recherche par **produit**, **gravité**, **statut** ou **code article**, et de forcer un **agent** précis plutôt que le routage automatique.

### En ligne de commande

```bash
docker compose exec app python -m agents.agents "Quelles anomalies sont liées aux radiations ?"
```

---

## 9. Évaluation

Un RAG doit être **mesuré**, pas seulement testé à la main. Le jeu de référence contient **31 questions** de 4 types :

| Type | Nombre | Exemple |
|---|---|---|
| Identifiant exact | 10 | « Quelle est la cause de l'anomalie ANO-0099 ? » |
| Code article | 8 | « Quelles anomalies concernent le code article ART-46048 ? » |
| Sémantique (reformulée) | 10 | « Pourquoi la puissance d'émission chute-t-elle quand il fait chaud ? » |
| Hors sujet | 3 | « Quelle est la procédure de congés payés ? » |

```bash
# Construire le jeu de questions
docker compose exec app python -m eval.make_questions

# Évaluation complète (recherche + génération)
docker compose exec app python -m eval.run_eval

# Recherche seule (quelques secondes)
docker compose exec app python -m eval.run_eval --no-llm
```

### Métriques

| Métrique | Définition | Résultat |
|---|---|---|
| **Hit@5** | Part des questions où au moins une bonne fiche est dans le top 5 | _à compléter_ |
| **MRR** | Moyenne de 1 / rang de la première bonne fiche (1 = toujours en tête) | _à compléter_ |
| **Rappel code article** | Part des fiches d'un code article effectivement retrouvées | _à compléter_ |
| **Taux d'hallucinations** | Part des réponses contenant une affirmation non justifiée par les sources (jugée par le LLM) | _à compléter_ |
| **Refus hors sujet** | Part des questions hors données correctement refusées | _à compléter_ |

Les résultats sont enregistrés dans `eval/results.json`.

> Le juge est le même petit modèle que celui qui répond : ses verdicts sont indicatifs. Un juge plus puissant donnerait une mesure plus fiable.

---

## 10. Choix techniques

**Pourquoi une recherche hybride ?**
Les embeddings comprennent les reformulations (« quand il fait chaud » ≈ « essais thermiques ») mais retrouvent mal les identifiants exacts comme `ART-46048`. BM25 fait l'inverse. Les combiner donne le meilleur des deux.

**Pourquoi une fusion RRF faite en Python ?**
Les scores BM25 et cosinus ne sont pas comparables entre eux. RRF n'utilise que les **rangs**, ce qui rend la fusion robuste. Elle est codée en Python, car le RRF natif d'Elasticsearch n'est pas disponible dans toutes les licences.

**Pourquoi une recherche exacte séparée ?**
Un utilisateur qui tape `ANO-0007` veut *cette* fiche, pas des fiches « proches ». Une expression régulière détecte les identifiants et interroge les champs `keyword`.

**Pourquoi des agents spécialisés ?**
Chaque type de fiche a sa structure et ses questions typiques. Un agent dédié restreint le périmètre de recherche, ce qui donne moins de bruit, et adapte la présentation de la réponse.

**Pourquoi des modèles locaux ?**
Les données qualité d'un industriel sont confidentielles. Avec Ollama, rien ne part vers une API externe.

**Pourquoi une fiche = un chunk ?**
Les fiches sont courtes (quelques lignes). Pour de longs documents PDF, il faudrait les découper en morceaux d'environ 500 tokens avec un chevauchement.

**Pourquoi une température de 0 ?**
Pour des réponses factuelles et reproductibles.

---

## 11. Limites et pistes d'amélioration

**Limites actuelles**
- Le routeur par LLM se trompe parfois avec un petit modèle de 3B paramètres, par exemple en envoyant une question hors sujet vers l'agent anomalies.
- Les données sont synthétiques : les formulations sont moins variées que des données réelles.
- Pas de gestion de l'historique de conversation : chaque question est traitée seule.

**Pistes d'amélioration**
- [ ] Ingestion de vrais documents (PDF, Excel) avec découpage intelligent
- [ ] *Reranker* (cross-encoder) après la fusion pour affiner le top 5
- [ ] Orchestration des agents avec **LangGraph**
- [ ] Comparaison de plusieurs LLM (Mistral, Llama 3.1 8B, API Claude ou GPT) sur le jeu d'évaluation
- [ ] Mémoire conversationnelle pour les questions de suivi
- [ ] Retour utilisateur 👍/👎 pour enrichir l'évaluation
- [ ] Authentification et gestion des droits d'accès aux fiches

---

## 12. Auteur

**Ton Prénom Nom** · [GitHub @manaflaassiri03-lang](https://github.com/manaflaassiri03-lang)

Projet réalisé pour mettre en pratique la mise en œuvre d'une architecture RAG multi-agents sur des données industrielles : Elasticsearch, LLM locaux, agents, évaluation et déploiement Docker.
