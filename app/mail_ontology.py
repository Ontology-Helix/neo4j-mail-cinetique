# Rôle : Ingénieur de données (modèle) + Développeur Python (Pydantic v2 / Neontology).
# Ce fichier démontre une ontologie de messagerie typée : une clé métier par nœud (contrainte en base) et des relations
# nommées en verbe, lisibles de gauche à droite.
"""Ontologie : Contact, FilDiscussion, Message, ReunionVisio, BrouillonGenere, PreuveEnvoi.

Sens des relations :
  (:Contact)-[:A_ENVOYE]->(:Message)-[:APPARTIENT_A_FIL]->(:FilDiscussion)
  (:FilDiscussion)-[:NECESSITE_REUNION]->(:ReunionVisio)
  (:FilDiscussion)-[:A_BROUILLON_PROPOSE]->(:BrouillonGenere)-[:PROPOSE_REUNION]->(:ReunionVisio)
  (:BrouillonGenere)-[:A_ETE_ENVOYE]->(:PreuveEnvoi)
Le texte intégral d'un message n'est jamais stocké : seulement un résumé factuel et l'intention détectée (minimisation RGPD).
"""
from __future__ import annotations

from datetime import datetime
from typing import ClassVar, Literal, Optional

from neontology import BaseNode, BaseRelationship

Sens = Literal["Entrant", "Sortant"]
StatutSuivi = Literal["En_Attente_Reponse", "Action_Requise", "Reunion_A_Planifier", "Clos"]
StatutValidation = Literal["A_VALIDER", "VALIDE_ENVOYE", "REJETE"]
StatutReunion = Literal["Proposee", "Confirmee", "Annulee"]


class ContactNode(BaseNode):
    __primarylabel__: ClassVar[str] = "Contact"
    __primaryproperty__: ClassVar[str] = "email"
    email: str
    nom: Optional[str] = None
    organisation: Optional[str] = None
    niveau_priorite: int = 2


class FilDiscussionNode(BaseNode):
    __primarylabel__: ClassVar[str] = "FilDiscussion"
    __primaryproperty__: ClassVar[str] = "thread_id"
    thread_id: str
    sujet: str
    statut_suivi: StatutSuivi = "En_Attente_Reponse"
    derniere_activite: datetime


class MessageNode(BaseNode):
    __primarylabel__: ClassVar[str] = "Message"
    __primaryproperty__: ClassVar[str] = "message_id"
    message_id: str
    sens: Sens
    horodatage: datetime
    intention_detectee: str
    resume_fait: str


class ReunionVisioNode(BaseNode):
    __primarylabel__: ClassVar[str] = "ReunionVisio"
    __primaryproperty__: ClassVar[str] = "id"
    id: str
    lien_proton_meet: str
    date_proposee: datetime
    fin_proposee: Optional[datetime] = None
    statut_confirmation: StatutReunion = "Proposee"


class BrouillonGenereNode(BaseNode):
    __primarylabel__: ClassVar[str] = "BrouillonGenere"
    __primaryproperty__: ClassVar[str] = "id"
    id: str
    destinataire: str
    sujet: str
    texte_propose: str
    statut_validation: StatutValidation = "A_VALIDER"
    cree_par: Literal["regles", "regles+modele"] = "regles"


class PreuveEnvoiNode(BaseNode):
    """Trace d'audit d'un envoi : qui a validé, quand, l'empreinte du texte envoyé et l'identifiant SMTP."""
    __primarylabel__: ClassVar[str] = "PreuveEnvoi"
    __primaryproperty__: ClassVar[str] = "id"
    id: str
    valide_par: str
    valide_le: datetime
    sha256_texte: str
    message_id_smtp: Optional[str] = None


class AEnvoye(BaseRelationship):
    __relationshiptype__: ClassVar[str] = "A_ENVOYE"
    source: ContactNode
    target: MessageNode


class AppartientAFil(BaseRelationship):
    __relationshiptype__: ClassVar[str] = "APPARTIENT_A_FIL"
    source: MessageNode
    target: FilDiscussionNode


class NecessiteReunion(BaseRelationship):
    __relationshiptype__: ClassVar[str] = "NECESSITE_REUNION"
    source: FilDiscussionNode
    target: ReunionVisioNode


class ABrouillonPropose(BaseRelationship):
    __relationshiptype__: ClassVar[str] = "A_BROUILLON_PROPOSE"
    source: FilDiscussionNode
    target: BrouillonGenereNode


class ProposeReunion(BaseRelationship):
    __relationshiptype__: ClassVar[str] = "PROPOSE_REUNION"
    source: BrouillonGenereNode
    target: ReunionVisioNode


class AEteEnvoye(BaseRelationship):
    __relationshiptype__: ClassVar[str] = "A_ETE_ENVOYE"
    source: BrouillonGenereNode
    target: PreuveEnvoiNode
