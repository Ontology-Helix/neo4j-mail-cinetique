# Rôle : Développeur Python. Fixtures : le fil fictif généré, rejoué en MessageBrut, sans base ni réseau.
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from app.pont_bridge import MessageBrut  # noqa: E402

LIEN = "https://meet.proton.me/join/id-DEMO000#pwd-demo"


@pytest.fixture
def fil():
    data = json.loads((RACINE / "data" / "fil_demo.json").read_text(encoding="utf-8"))
    return [MessageBrut(message_id=m["message_id"], expediteur=m["expediteur"], nom_expediteur=m["nom"],
                        destinataires=tuple(m["destinataires"]), sujet=m["sujet"],
                        horodatage=datetime.fromisoformat(m["horodatage"]), corps=m["corps"]) for m in data]
