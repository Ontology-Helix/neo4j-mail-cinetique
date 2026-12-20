# Rôle : Ingénieur de contexte + Développeur Python. Le pipeline : fil lu → graphe → intention → réunion → brouillon.
# Ce fichier démontre la règle d'or « brouillon / validation humaine » : ce module n'importe PAS smtplib et n'appelle jamais
# PontBridge.envoyer. Il dépose un brouillon ; seul POST /messagerie/valider-envoi peut envoyer (épreuve test_aucun_envoi).
"""Traite un fil (liste de MessageBrut) pour une boîte donnée et rend le Plan + le texte du brouillon."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, time, timezone
from typing import Callable, Optional, Sequence
from zoneinfo import ZoneInfo

from . import mail_ontology as mo
from . import regles
from .depot import Plan
from .pont_bridge import MessageBrut

PARIS = ZoneInfo("Europe/Paris")


def _id(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def _resume(texte: str, n: int = 160) -> str:
    """Résumé FACTUEL et court : la première phrase utile, jamais le corps entier (minimisation)."""
    t = " ".join(regles.corps_utile(texte).split())
    return t[:n]


def _prenom(nom: str, email: str) -> str:
    base = (nom or email.split("@")[0]).strip()
    base = re.sub(r"(media|pro|contact)$", "", base, flags=re.I) or base
    return base.split()[0].capitalize()


@dataclass
class Resultat:
    plan: Plan
    fil: mo.FilDiscussionNode
    intention: str
    brouillon: Optional[mo.BrouillonGenereNode]
    reunion: Optional[mo.ReunionVisioNode]


def traiter_fil(messages: Sequence[MessageBrut], ma_boite: str, lien_meet: str, signature: str,
                maintenant: Optional[datetime] = None, preference: Optional[time] = None,
                reformuler: Optional[Callable[[str, str, str], tuple[str, bool]]] = None) -> Resultat:
    maintenant = maintenant or datetime.now(timezone.utc)
    ma_boite = ma_boite.lower()
    if not messages:
        raise ValueError("fil vide")
    tries = sorted(messages, key=lambda m: m.horodatage)
    racine = tries[0]
    thread_id = _id(re.sub(r"^(re|tr|fwd?)\s*:\s*", "", racine.sujet, flags=re.I).strip().lower(),
                    *sorted({m.expediteur for m in tries} | {d for m in tries for d in m.destinataires}))
    plan = Plan()
    vus: list[regles.MessageVu] = []
    noeuds_msg = []
    for m in tries:
        sens = "Sortant" if m.expediteur == ma_boite else "Entrant"
        intention = regles.detecter_intention(m.corps, m.horodatage.astimezone(PARIS)) if sens == "Entrant" else "Information"
        mn = mo.MessageNode(message_id=m.message_id or _id(m.expediteur, m.horodatage.isoformat()), sens=sens,
                            horodatage=m.horodatage, intention_detectee=intention, resume_fait=_resume(m.corps))
        contact = mo.ContactNode(email=m.expediteur, nom=m.nom_expediteur or None)
        plan.noeuds += [contact, mn]
        noeuds_msg.append((m, mn, contact))
        vus.append(regles.MessageVu(sens, m.horodatage))
    dernier_m, dernier_n, dernier_c = noeuds_msg[-1]
    intention = dernier_n.intention_detectee
    statut = regles.statut_fil(vus, maintenant, intention)
    fil = mo.FilDiscussionNode(thread_id=thread_id, sujet=racine.sujet, statut_suivi=statut, derniere_activite=dernier_m.horodatage)
    plan.noeuds.append(fil)
    for _, mn, c in noeuds_msg:
        plan.relations += [mo.AEnvoye(source=c, target=mn), mo.AppartientAFil(source=mn, target=fil)]

    brouillon = reunion = None
    if dernier_n.sens == "Entrant" and statut in ("Reunion_A_Planifier", "Action_Requise"):
        creneau = regles.extraire_creneau(dernier_m.corps, dernier_m.horodatage.astimezone(PARIS))
        if creneau:
            debut, fin = regles.choisir_heure(creneau, preference)
            d_debut = datetime.combine(creneau.jour, debut, PARIS)
            reunion = mo.ReunionVisioNode(id=_id(thread_id, d_debut.isoformat()), lien_proton_meet=lien_meet,
                                          date_proposee=d_debut, fin_proposee=datetime.combine(creneau.jour, fin, PARIS))
            texte = regles.rediger_reponse(_prenom(dernier_c.nom or "", dernier_c.email), creneau, debut, fin, lien_meet, signature)
            cree_par = "regles"
            if reformuler:
                texte, utilise = reformuler(texte, lien_meet, regles.corps_utile(dernier_m.corps))
                cree_par = "regles+modele" if utilise else "regles"
            sujet = racine.sujet if racine.sujet.lower().startswith("re:") else f"Re: {racine.sujet}"
            brouillon = mo.BrouillonGenereNode(id=_id(thread_id, dernier_n.message_id, debut.isoformat()),
                                               destinataire=dernier_c.email, sujet=sujet, texte_propose=texte, cree_par=cree_par)
            plan.noeuds += [reunion, brouillon]
            plan.relations += [mo.NecessiteReunion(source=fil, target=reunion), mo.ABrouillonPropose(source=fil, target=brouillon),
                               mo.ProposeReunion(source=brouillon, target=reunion)]
    return Resultat(plan, fil, intention, brouillon, reunion)
