# Rôle : Développeur Python. Adaptateur Proton Mail Bridge : IMAP/SMTP LOCAL (127.0.0.1), aucune API distante.
# Ce fichier démontre l'intégration souveraine : Proton chiffre de bout en bout et n'expose pas d'API REST de lecture ;
# Bridge, installé sur le poste, déchiffre localement et sert IMAP (1143) et SMTP (1025) en STARTTLS.
"""Lecture d'un fil en mémoire, dépôt d'un brouillon dans « Drafts », envoi SMTP (appelé UNIQUEMENT par la route de validation).

Les identifiants sont ceux qu'AFFICHE Bridge (pas le mot de passe du compte Proton), lus dans l'environnement.
Bridge présente un certificat auto-signé : on l'accepte UNIQUEMENT sur 127.0.0.1 (refus nommé pour tout autre hôte).
"""
from __future__ import annotations

import email
import imaplib
import os
import smtplib
import ssl
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import make_msgid, parsedate_to_datetime, parseaddr
from typing import Optional

HOTES_LOCAUX = {"127.0.0.1", "localhost", "::1"}


@dataclass(frozen=True)
class MessageBrut:
    message_id: str
    expediteur: str
    nom_expediteur: str
    destinataires: tuple[str, ...]
    sujet: str
    horodatage: datetime
    corps: str
    references: str = ""


def _env(nom: str, defaut: Optional[str] = None) -> str:
    v = os.environ.get(nom, defaut)
    if v is None or v == "":
        raise RuntimeError(f"variable d'environnement absente : {nom} (voir .env.exemple)")
    return v


def _contexte_local(hote: str) -> ssl.SSLContext:
    if hote not in HOTES_LOCAUX:
        raise RuntimeError(f"hôte refusé : {hote}. Le pont ne parle qu'à Bridge sur le poste (127.0.0.1)")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE      # certificat auto-signé de Bridge, boucle locale seulement
    return ctx


def _corps_texte(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for partie in msg.walk():
            if partie.get_content_type() == "text/plain" and not partie.get_filename():
                return partie.get_payload(decode=True).decode(partie.get_content_charset() or "utf-8", "replace")
        return ""
    return msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8", "replace")


def analyser(octets: bytes) -> MessageBrut:
    msg = email.message_from_bytes(octets)
    nom, adr = parseaddr(msg.get("From", ""))
    dest = tuple(parseaddr(a)[1].lower() for a in (msg.get_all("To", []) or []))
    quand = parsedate_to_datetime(msg["Date"]) if msg.get("Date") else datetime.now(timezone.utc)
    return MessageBrut(message_id=(msg.get("Message-ID") or "").strip(), expediteur=adr.lower(), nom_expediteur=nom,
                       destinataires=dest, sujet=str(email.header.make_header(email.header.decode_header(msg.get("Subject", "")))),
                       horodatage=quand, corps=_corps_texte(msg), references=msg.get("References", ""))


class PontBridge:
    def __init__(self) -> None:
        self.hote = _env("BRIDGE_IMAP_HOTE", "127.0.0.1")
        self.port_imap = int(_env("BRIDGE_IMAP_PORT", "1143"))
        self.port_smtp = int(_env("BRIDGE_SMTP_PORT", "1025"))
        self.utilisateur = _env("BRIDGE_UTILISATEUR")
        self._mdp = _env("BRIDGE_MOT_DE_PASSE")
        self.brouillons = _env("BRIDGE_DOSSIER_BROUILLONS", "Drafts")

    def _imap(self) -> imaplib.IMAP4:
        c = imaplib.IMAP4(self.hote, self.port_imap)
        c.starttls(_contexte_local(self.hote))
        c.login(self.utilisateur, self._mdp)
        return c

    def fil_avec(self, correspondant: str, dossiers=("INBOX", "Sent"), limite: int = 20) -> list[MessageBrut]:
        """Messages échangés avec un correspondant, EN MÉMOIRE seulement. Recherche paramétrée par IMAP (FROM / TO)."""
        sortie: list[MessageBrut] = []
        c = self._imap()
        try:
            for dossier in dossiers:
                if c.select(f'"{dossier}"', readonly=True)[0] != "OK":
                    continue
                for critere in ("FROM", "TO"):
                    _, data = c.search(None, critere, f'"{correspondant}"')
                    for num in data[0].split()[-limite:]:
                        _, morceaux = c.fetch(num, "(BODY.PEEK[])")   # PEEK : ne marque pas comme lu
                        sortie.append(analyser(morceaux[0][1]))
        finally:
            c.logout()
        vus, uniques = set(), []
        for m in sorted(sortie, key=lambda m: m.horodatage):
            if m.message_id not in vus:
                vus.add(m.message_id)
                uniques.append(m)
        return uniques

    @staticmethod
    def composer(expediteur: str, destinataire: str, sujet: str, texte: str, en_reponse_a: str = "") -> EmailMessage:
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = expediteur, destinataire, sujet
        m["Message-ID"] = make_msgid(domain=expediteur.split("@")[-1])
        if en_reponse_a:
            m["In-Reply-To"] = m["References"] = en_reponse_a
        m.set_content(texte)
        return m

    def deposer_brouillon(self, message: EmailMessage) -> None:
        """APPEND dans Drafts avec le drapeau \\Draft : le message apparaît dans « Brouillons » de Proton, prêt à relire."""
        c = self._imap()
        try:
            typ, _ = c.append(f'"{self.brouillons}"', r"(\Draft \Seen)", imaplib.Time2Internaldate(time.time()), message.as_bytes())
            if typ != "OK":
                raise RuntimeError(f"Bridge a refusé le brouillon ({typ})")
        finally:
            c.logout()

    def envoyer(self, message: EmailMessage) -> str:
        """N'est appelé QUE par la route de validation humaine (app.main). Retourne le Message-ID envoyé."""
        with smtplib.SMTP(self.hote, self.port_smtp) as s:
            s.starttls(context=_contexte_local(self.hote))
            s.login(self.utilisateur, self._mdp)
            s.send_message(message)
        return message["Message-ID"]
