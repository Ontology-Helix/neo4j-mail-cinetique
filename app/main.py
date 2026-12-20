# Rôle : Développeur Python (FastAPI, contrat OpenAPI strict). La couche cinétique : le graphe décide, l'humain envoie.
"""API de gouvernance de messagerie.

  GET  /messagerie/actions-requises             fils à traiter et brouillons prêts (lecture)
  POST /messagerie/valider-envoi/{brouillon_id}  envoi SMTP RÉEL, uniquement sur validation humaine, avec preuve d'audit

Trois verrous avant tout envoi : jeton d'opérateur (MESSAGERIE_JETON_OPERATEUR), interrupteur MESSAGERIE_ENVOI_ACTIF=1,
et confirmation explicite de l'empreinte du texte relu (le texte envoyé est exactement celui que l'humain a vu).
Lancer : `uvicorn app.main:app` (variables : voir .env.exemple).
"""
from __future__ import annotations

import hashlib
import hmac
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import mail_ontology as mo
from .depot import Depot, MemoireDepot

app = FastAPI(title="neo4j-mail-cinetique", version="0.1.0",
              description="Gouvernance ontologique de messagerie et d'agenda : brouillons générés, envoi validé par un humain.")
_depot: Optional[Depot] = None
_pont = None


def depot() -> Depot:
    global _depot
    if _depot is None:
        if os.environ.get("NEO4J_URI"):
            from .depot import Neo4jDepot
            _depot = Neo4jDepot()
        else:
            _depot = MemoireDepot()
    return _depot


def pont():
    global _pont
    if _pont is None:
        from .pont_bridge import PontBridge
        _pont = PontBridge()
    return _pont


def operateur(x_operateur_jeton: Optional[str] = Header(default=None)) -> str:
    attendu = os.environ.get("MESSAGERIE_JETON_OPERATEUR", "")
    if not attendu or not (x_operateur_jeton and hmac.compare_digest(x_operateur_jeton, attendu)):
        raise HTTPException(401, "jeton d'opérateur absent ou faux")
    return "operateur"


class FilAction(BaseModel):
    thread_id: str
    sujet: str
    statut: str
    brouillons: list[str]


class Validation(BaseModel):
    sha256_texte: str = Field(min_length=64, max_length=64, description="Empreinte du texte relu par l'humain")
    valide_par: str = Field(min_length=1, max_length=80)


class ReponseEnvoi(BaseModel):
    brouillon_id: str
    statut: str
    preuve_id: str
    message_id_smtp: str


def empreinte(texte: str) -> str:
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


@app.get("/messagerie/actions-requises", response_model=list[FilAction])
def actions_requises() -> list[FilAction]:
    return [FilAction(**r) for r in depot().actions_requises()]


@app.post("/messagerie/valider-envoi/{brouillon_id}", response_model=ReponseEnvoi, dependencies=[Depends(operateur)])
def valider_envoi(brouillon_id: str, v: Validation) -> ReponseEnvoi:
    if os.environ.get("MESSAGERIE_ENVOI_ACTIF") != "1":
        raise HTTPException(423, "envoi désactivé (MESSAGERIE_ENVOI_ACTIF≠1) : le brouillon reste dans Proton")
    b = depot().brouillon(brouillon_id)
    if b is None:
        raise HTTPException(404, "brouillon inconnu")
    if b.statut_validation != "A_VALIDER":
        raise HTTPException(409, f"brouillon déjà traité ({b.statut_validation})")
    if not hmac.compare_digest(empreinte(b.texte_propose), v.sha256_texte):
        raise HTTPException(409, "le texte a changé depuis la relecture : relire puis revalider")
    expediteur = os.environ.get("MESSAGERIE_EXPEDITEUR") or pont().utilisateur
    msg = pont().composer(expediteur, b.destinataire, b.sujet, b.texte_propose)
    mid = pont().envoyer(msg)
    preuve = mo.PreuveEnvoiNode(id=str(uuid.uuid4()), valide_par=v.valide_par, valide_le=datetime.now(timezone.utc),
                                sha256_texte=v.sha256_texte, message_id_smtp=mid)
    depot().marquer_envoye(brouillon_id, preuve)
    return ReponseEnvoi(brouillon_id=brouillon_id, statut="VALIDE_ENVOYE", preuve_id=preuve.id, message_id_smtp=mid)
