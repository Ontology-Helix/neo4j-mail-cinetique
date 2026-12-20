# Rôle : Ingénieur de données. Fil de démonstration GÉNÉRÉ (personnes et sociétés fictives) : aucune donnée réelle versionnée.
"""Écrit data/fil_demo.json : un échange fictif où le correspondant propose « lundi prochain entre 17h et 18h30 »."""
from __future__ import annotations

import json
from pathlib import Path

FIL = [
    {"message_id": "<demo-1@exemple.test>", "expediteur": "conseil@cabinet-exemple.test", "nom": "Camille Exemple",
     "destinataires": ["contact@societe-demo.test"], "sujet": "Infrastructure client en marque blanche",
     "horodatage": "2026-12-14T10:05:00+01:00",
     "corps": "Bonjour, nous cherchons une infrastructure client en marque blanche. Pouvez-vous m'en dire plus ?"},
    {"message_id": "<demo-2@exemple.test>", "expediteur": "contact@societe-demo.test", "nom": "Équipe Démo",
     "destinataires": ["conseil@cabinet-exemple.test"], "sujet": "Re: Infrastructure client en marque blanche",
     "horodatage": "2026-12-15T09:12:00+01:00",
     "corps": "Bonjour Camille, avec plaisir. Le plus simple est d'en parler de vive voix."},
    {"message_id": "<demo-3@exemple.test>", "expediteur": "conseil@cabinet-exemple.test", "nom": "Camille Exemple",
     "destinataires": ["contact@societe-demo.test"], "sujet": "Re: Infrastructure client en marque blanche",
     "horodatage": "2026-12-18T16:40:00+01:00",
     "corps": "Merci. On peut se parler lundi prochain si possible, je suis disponible entre 17h et 18h30.\n\n"
              "Le 15 déc. 2026, Équipe Démo a écrit :\n> Le plus simple est d'en parler de vive voix."},
]

if __name__ == "__main__":
    (Path(__file__).parent / "fil_demo.json").write_text(json.dumps(FIL, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(FIL)} messages fictifs écrits")
