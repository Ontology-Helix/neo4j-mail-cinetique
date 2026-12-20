# Rôle : Ingénieur de contexte. Le cœur DÉTERMINISTE : intention, créneau, statut d'un fil, texte de réponse.
# Ce fichier démontre qu'aucune décision (intention, destinataire, créneau, envoi) n'est confiée au modèle de langage :
# des règles lisibles décident, le modèle ne fait au plus que reformuler, et sa sortie est vérifiée.
"""Règles pures, sans base ni réseau : testables en isolement (tests/test_regles.py)."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal, Optional, Sequence

Intention = Literal["Proposition_Date_Reunion", "Demande_Reunion", "Question", "Information"]
StatutSuivi = Literal["En_Attente_Reponse", "Action_Requise", "Reunion_A_Planifier", "Clos"]

JOURS = {"lundi": 0, "mardi": 1, "mercredi": 2, "jeudi": 3, "vendredi": 4, "samedi": 5, "dimanche": 6,
         "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
MOTS_REUNION = ("se parler", "s'appeler", "appel", "visio", "reunion", "rendez-vous", "rdv", "echanger", "call",
                "meeting", "disponible", "dispo", "creneau")
HEURE = r"(\d{1,2})\s*(?:h|:)\s*(\d{2})?"


def _plat(texte: str) -> str:
    """Minuscules sans accents : la règle ne dépend pas de la frappe (« réunion » = « reunion »)."""
    t = unicodedata.normalize("NFKD", texte.lower())
    return "".join(c for c in t if not unicodedata.combining(c)).replace("’", "'")


def corps_utile(texte: str) -> str:
    """Retire la citation du message précédent (« On … wrote: », « Le … a écrit : », lignes « > ») : seule la parole
    nouvelle de l'expéditeur compte. Sans cela, notre propre proposition citée serait relue comme la sienne."""
    lignes = []
    for ligne in texte.splitlines():
        if re.match(r"^\s*(On .+ wrote:|Le .+ a écrit\s?:)", ligne):
            break
        if not ligne.lstrip().startswith(">"):
            lignes.append(ligne)
    return "\n".join(lignes)


@dataclass(frozen=True)
class Creneau:
    jour: date
    debut: time
    fin: Optional[time]


def extraire_creneau(texte: str, reference: datetime) -> Optional[Creneau]:
    """« lundi prochain … entre 17h et 18h30 » → le prochain lundi STRICTEMENT après la date de référence (le message)."""
    t = _plat(corps_utile(texte))
    jour = next((JOURS[j] for j in JOURS if re.search(rf"\b{j}\b", t)), None)
    heures = re.findall(HEURE, t)
    if jour is None or not heures:
        return None
    ecart = (jour - reference.weekday()) % 7 or 7
    h1 = time(int(heures[0][0]) % 24, int(heures[0][1] or 0))
    h2 = time(int(heures[1][0]) % 24, int(heures[1][1] or 0)) if len(heures) > 1 else None
    return Creneau(reference.date() + timedelta(days=ecart), h1, h2)


def detecter_intention(texte: str, reference: datetime) -> Intention:
    t = _plat(corps_utile(texte))
    parle_reunion = any(m in t for m in MOTS_REUNION)
    if parle_reunion and extraire_creneau(texte, reference):
        return "Proposition_Date_Reunion"
    if parle_reunion:
        return "Demande_Reunion"
    if "?" in t:
        return "Question"
    return "Information"


@dataclass(frozen=True)
class MessageVu:
    sens: Literal["Entrant", "Sortant"]
    horodatage: datetime


def statut_fil(messages: Sequence[MessageVu], maintenant: datetime, intention_dernier: Intention,
               heures_relance: int = 48) -> StatutSuivi:
    """R1 + R3. Dernier message sortant ⇒ on attend l'autre. Dernier entrant avec proposition ⇒ réunion à planifier,
    sans attendre 48 h (une date proposée périme vite). Dernier entrant de plus de 48 h ⇒ action requise."""
    if not messages:
        return "Clos"
    dernier = max(messages, key=lambda m: m.horodatage)
    if dernier.sens == "Sortant":
        return "En_Attente_Reponse"
    if intention_dernier in ("Proposition_Date_Reunion", "Demande_Reunion"):
        return "Reunion_A_Planifier"
    if maintenant - dernier.horodatage > timedelta(hours=heures_relance):
        return "Action_Requise"
    return "En_Attente_Reponse"


def choisir_heure(creneau: Creneau, preference: Optional[time] = None, duree_min: int = 30) -> tuple[time, time]:
    """Heure proposée : la préférence de l'humain si elle tient dans la fenêtre, sinon le début de la fenêtre."""
    debut = creneau.debut
    if preference and preference >= creneau.debut and (creneau.fin is None or preference < creneau.fin):
        debut = preference
    fin = (datetime.combine(creneau.jour, debut) + timedelta(minutes=duree_min)).time()
    if creneau.fin and fin > creneau.fin:
        fin = creneau.fin
    return debut, fin


JOURS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
           "novembre", "décembre"]


def _h(t: time) -> str:
    return f"{t.hour} h {t.minute:02d}"


def rediger_reponse(prenom: str, creneau: Creneau, debut: time, fin: time, lien_meet: str, signature: str,
                    tutoiement: bool = True) -> str:
    """Gabarit déterministe. Le lien est inséré par le code : il ne peut ni manquer ni être altéré par un modèle."""
    jour = f"{JOURS_FR[creneau.jour.weekday()].capitalize()} {creneau.jour.day} {MOIS_FR[creneau.jour.month - 1]}"
    te, ton, dis = ("te", "ton", "dis-le-moi") if tutoiement else ("vous", "votre", "dites-le-moi")
    fenetre = f", dans {ton} créneau" if creneau.fin else ""
    return (f"Bonjour {prenom},\n\n"
            f"Merci pour {ton} retour. {jour} me convient très bien : je {te} propose {_h(debut)} – {_h(fin)} "
            f"(heure de Paris){fenetre}.\n\n"
            f"Nous échangerons en visio sur Proton Meet, chiffré de bout en bout, sans compte ni installation :\n"
            f"{lien_meet}\n\n"
            f"Si l'horaire ne {te} convient plus, {dis} et je décale.\n\n"
            f"Belle soirée,\n{signature}\n")


def sortie_modele_recevable(texte_modele: str, lien_meet: str, interdits: Sequence[str] = ("http",)) -> bool:
    """Garde anti-injection : une reformulation du modèle n'est gardée que si elle contient le lien EXACT et aucun autre
    lien. Un courriel piégé qui pousserait le modèle à insérer une URL ou à changer de lien est ainsi rejeté."""
    if lien_meet not in texte_modele:
        return False
    autres = texte_modele.replace(lien_meet, "")
    return not any(i in autres.lower() for i in interdits)
