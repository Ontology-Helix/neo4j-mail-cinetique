# Rôle : Développeur Python. Traitement d'un fil RÉEL, en mémoire, via Bridge local. N'écrit RIEN dans le dépôt.
"""Usage : python -m app.traiter_reel <correspondant@domaine> [--heure 17:30] [--deposer]

Lit le fil avec le correspondant (INBOX + Sent) par Bridge, joue le pipeline, affiche la synthèse et le brouillon.
--deposer : place le brouillon dans « Brouillons » de Proton (APPEND IMAP). JAMAIS d'envoi : il reste le clic de l'humain.
Lien de visio : PROTON_MEET_ROOM_URL (environnement). Graphe : Neo4j si NEO4J_URI est posé, sinon mémoire.
"""
from __future__ import annotations

import argparse
import os
from datetime import time

from .agent_messagerie import traiter_fil
from .pont_bridge import PontBridge
from .redaction_modele import reformuler


def principal() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("correspondant")
    ap.add_argument("--heure", default=None)
    ap.add_argument("--deposer", action="store_true")
    ap.add_argument("--signature", default=os.environ.get("MESSAGERIE_SIGNATURE", ""))
    a = ap.parse_args()
    pont = PontBridge()
    lien = os.environ["PROTON_MEET_ROOM_URL"]
    messages = pont.fil_avec(a.correspondant)
    pref = time.fromisoformat(a.heure) if a.heure else None
    res = traiter_fil(messages, os.environ.get("MESSAGERIE_EXPEDITEUR", pont.utilisateur), lien, a.signature,
                      preference=pref, reformuler=reformuler)
    print(f"Fil : {res.fil.sujet} · {len(messages)} messages · statut {res.fil.statut_suivi} · intention {res.intention}")
    if res.brouillon is None:
        print("Aucun brouillon : pas de créneau détecté dans le dernier message entrant.")
        return
    print(f"Réunion proposée : {res.reunion.date_proposee:%d/%m %H:%M}–{res.reunion.fin_proposee:%H:%M}\n---\n{res.brouillon.texte_propose}---")
    if os.environ.get("NEO4J_URI"):
        from .depot import Neo4jDepot
        Neo4jDepot().poser(res.plan)
    if a.deposer:
        pont.deposer_brouillon(pont.composer(os.environ.get("MESSAGERIE_EXPEDITEUR", pont.utilisateur), res.brouillon.destinataire,
                                             res.brouillon.sujet, res.brouillon.texte_propose))
        print("Brouillon déposé dans Proton (Brouillons). Envoi : clic humain.")


if __name__ == "__main__":
    principal()
