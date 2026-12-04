"""Génère des données synthétiques réalistes : anomalies, risques et demandes CCB.

Usage : python data/generate_data.py
Produit data/anomalies.json, data/risques.json, data/ccb.json
"""
import json
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)
OUT = Path(__file__).parent

PRODUITS = {
    "TTC-Nano": "TN", "TTC-Micro": "TM", "Modem-S": "MS", "Antenne-X": "AX",
}
# Chaque produit a un petit lot de codes article : plusieurs fiches partagent un même code.
CODES = {p: [f"ART-{random.randint(10000, 99999)}" for _ in range(5)] for p in PRODUITS}
GRAVITES = ["mineure", "majeure", "critique"]


def rand_date(start=date(2022, 1, 1), end=date(2026, 10, 31)) -> str:
    return (start + timedelta(days=random.randint(0, (end - start).days))).isoformat()


# (titre, description, cause, action corrective, question de test paraphrasée)
ANOMALY_TEMPLATES = [
    ("Perte de puissance émetteur",
     "Baisse de {n} dB de la puissance de sortie de l'émetteur bande S pendant les essais thermiques à {t}°C.",
     "Dérive du gain de l'amplificateur de puissance avec la température.",
     "Ajout d'une table de compensation en température dans le logiciel de bord.",
     "Pourquoi la puissance d'émission chute-t-elle quand il fait chaud ?"),
    ("Désynchronisation du récepteur",
     "Le récepteur perd la synchronisation trame après {n} minutes de fonctionnement continu.",
     "Dérive de l'oscillateur local au-delà de la plage d'accrochage de la boucle.",
     "Élargissement de la bande de la boucle de recherche de fréquence.",
     "Quel problème de perte de synchro a été vu sur le récepteur ?"),
    ("Basculement SEU dans le FPGA",
     "Corruption d'un registre de configuration du FPGA observée lors des essais sous faisceau de protons ({n} événements).",
     "Absence de protection contre les Single Event Upsets sur les registres critiques.",
     "Triplication (TMR) des registres critiques et scrubbing périodique de la configuration.",
     "Y a-t-il eu des problèmes liés aux radiations sur le FPGA ?"),
    ("Erreur CRC sur la télécommande",
     "Taux de trames de télécommande rejetées pour erreur CRC supérieur à {n} % en bord de couverture.",
     "Seuil de démodulation trop optimiste à faible rapport signal sur bruit.",
     "Ajustement du seuil de démodulation et ajout d'un codage correcteur.",
     "Pourquoi des télécommandes sont-elles rejetées avec un signal faible ?"),
    ("Surconsommation au démarrage",
     "Pic de courant de {n} mA au démarrage dépassant la spécification de l'alimentation plateforme.",
     "Charge simultanée des condensateurs de découplage sans limitation de courant.",
     "Ajout d'un circuit de démarrage progressif (soft-start).",
     "Quel est le problème de courant d'appel à la mise sous tension ?"),
    ("Fissure de soudure après vibrations",
     "Fissure détectée sur une soudure du connecteur après essai de vibrations à {n} g RMS.",
     "Masse du connecteur non maintenue mécaniquement sur la carte.",
     "Ajout de points de collage et de vis de fixation du connecteur.",
     "Des soudures ont-elles cassé pendant les essais mécaniques ?"),
    ("Blocage du logiciel de bord",
     "Le logiciel de bord se bloque après réception de {n} télécommandes consécutives à haute cadence.",
     "Débordement du tampon de réception des télécommandes.",
     "Ajout d'un contrôle de taille et d'un watchdog logiciel.",
     "Le logiciel embarqué peut-il planter quand on envoie trop de commandes ?"),
    ("Dérive du TOS de l'antenne",
     "Le taux d'ondes stationnaires de l'antenne dépasse {n}:1 après cyclage thermique.",
     "Déformation du radôme due à un coefficient de dilatation mal choisi.",
     "Changement du matériau du radôme.",
     "Pourquoi l'adaptation de l'antenne se dégrade-t-elle après les cycles thermiques ?"),
    ("Télémesure corrompue",
     "Des valeurs de température aberrantes apparaissent dans {n} % des paquets de télémesure.",
     "Lecture du capteur pendant la conversion de l'ADC (absence de synchronisation).",
     "Synchronisation de la lecture sur le signal de fin de conversion.",
     "D'où viennent les températures fausses dans la télémesure ?"),
    ("Non-conformité fournisseur",
     "Un lot de {n} composants reçus présente un marquage non conforme à la fiche de commande.",
     "Erreur de conditionnement chez le distributeur.",
     "Mise en quarantaine du lot et audit du fournisseur.",
     "Avons-nous reçu des composants non conformes d'un fournisseur ?"),
]

RISK_TEMPLATES = [
    ("Obsolescence d'un composant FPGA", "Le FPGA utilisé risque d'être déclaré obsolète par le fabricant d'ici {n} ans.",
     "Achat d'un stock de sécurité et étude d'un FPGA de remplacement."),
    ("Retard de qualification", "La campagne de qualification thermique pourrait prendre {n} semaines de retard faute de créneau en chambre thermique.",
     "Réservation anticipée des moyens d'essai et recours à un laboratoire externe."),
    ("Sensibilité aux radiations", "Le taux d'événements singuliers pourrait dépasser l'exigence de {n} SEU/jour en orbite.",
     "Analyse de sensibilité et durcissement par TMR des fonctions critiques."),
    ("Dépendance à un fournisseur unique", "Un seul fournisseur qualifié pour l'amplificateur de puissance ; délai de {n} semaines.",
     "Qualification d'une seconde source."),
    ("Dépassement du budget de masse", "La masse de l'équipement pourrait dépasser la spécification de {n} g.",
     "Optimisation du boîtier et allègement des fixations."),
    ("Interférences électromagnétiques", "Risque de perturbation du récepteur par l'alimentation à découpage ({n} kHz).",
     "Ajout de filtrage et campagne d'essais CEM précoce."),
    ("Compétence clé", "Un seul expert maîtrise le code du modem ; départ possible dans {n} mois.",
     "Plan de transfert de compétences et documentation du code."),
    ("Évolution de la norme", "La norme de protocole de télécommande pourrait évoluer d'ici {n} mois.",
     "Veille normative et architecture logicielle configurable."),
]

CCB_TEMPLATES = [
    ("Modification du firmware émetteur", "Intégrer la compensation en température du gain dans le firmware v{n}.", "approuvée"),
    ("Changement de matériau du radôme", "Remplacer le matériau du radôme par un composite à faible dilatation.", "approuvée"),
    ("Ajout d'une interface CAN", "Ajouter le bus CAN aux interfaces de contrôle-commande (version {n}).", "en attente"),
    ("Second fournisseur amplificateur", "Qualifier un second fournisseur pour l'amplificateur de puissance.", "approuvée"),
    ("Durcissement FPGA", "Mettre en place la TMR et le scrubbing sur la révision {n} du FPGA.", "approuvée"),
    ("Changement de connecteur", "Remplacer le connecteur par un modèle à fixation par vis.", "rejetée"),
    ("Augmentation de la cadence de télémesure", "Passer la télémesure de 1 à {n} paquets par seconde.", "rejetée"),
    ("Mise à jour du watchdog", "Réduire le délai du watchdog logiciel à {n} ms.", "en attente"),
]


def make_anomalies(n=150):
    items = []
    for i in range(1, n + 1):
        t = random.randrange(len(ANOMALY_TEMPLATES))
        titre, desc, cause, action, _ = ANOMALY_TEMPLATES[t]
        produit = random.choice(list(PRODUITS))
        items.append({
            "id": f"ANO-{i:04d}", "doc_type": "anomalie", "template": t,
            "date": rand_date(), "produit": produit,
            "code_article": random.choice(CODES[produit]),
            "reference": f"REF-{PRODUITS[produit]}-{random.randint(1, 120):03d}",
            "gravite": random.choice(GRAVITES),
            "statut": random.choice(["ouverte", "en cours", "clôturée", "clôturée"]),
            "titre": titre,
            "description": desc.format(n=random.randint(2, 40), t=random.choice([-30, 60, 70, 85])),
            "cause": cause, "action_corrective": action,
        })
    return items


def make_risques(n=60):
    items = []
    for i in range(1, n + 1):
        titre, desc, mitig = random.choice(RISK_TEMPLATES)
        produit = random.choice(list(PRODUITS))
        items.append({
            "id": f"RSK-{i:04d}", "doc_type": "risque", "date": rand_date(),
            "produit": produit, "code_article": random.choice(CODES[produit]),
            "reference": f"REF-{PRODUITS[produit]}-{random.randint(1, 120):03d}",
            "probabilite": random.choice(["faible", "moyenne", "forte"]),
            "impact": random.choice(["faible", "moyen", "fort"]),
            "statut": random.choice(["ouvert", "maîtrisé", "clos"]),
            "titre": titre, "description": desc.format(n=random.randint(2, 18)),
            "mitigation": mitig,
        })
    return items


def make_ccb(anomalies, n=60):
    items = []
    for i in range(1, n + 1):
        titre, desc, decision = random.choice(CCB_TEMPLATES)
        produit = random.choice(list(PRODUITS))
        lien = random.choice([a["id"] for a in anomalies if a["produit"] == produit])
        items.append({
            "id": f"CCB-{i:04d}", "doc_type": "ccb", "date": rand_date(),
            "produit": produit, "code_article": random.choice(CODES[produit]),
            "reference": f"REF-{PRODUITS[produit]}-{random.randint(1, 120):03d}",
            "statut": decision, "titre": titre,
            "description": desc.format(n=random.randint(2, 9)),
            "justification": f"Demande liée à l'anomalie {lien}.",
            "anomalie_liee": lien,
        })
    return items


if __name__ == "__main__":
    anomalies = make_anomalies()
    datasets = {"anomalies": anomalies, "risques": make_risques(), "ccb": make_ccb(anomalies)}
    for name, items in datasets.items():
        (OUT / f"{name}.json").write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{name}: {len(items)} fiches")
