# Rôle : Développeur Python. Les trois verrous d'envoi et le contrat OpenAPI versionné.
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main
from app.agent_messagerie import traiter_fil
from app.depot import MemoireDepot

from .conftest import LIEN


class FauxPont:
    utilisateur = "contact@societe-demo.test"
    envois: list = []

    @staticmethod
    def composer(exp, dest, sujet, texte, en_reponse_a=""):
        return {"Message-ID": "<envoi-demo@societe-demo.test>", "to": dest, "texte": texte}

    def envoyer(self, msg):
        self.envois.append(msg)
        return msg["Message-ID"]


@pytest.fixture
def client(fil, monkeypatch):
    d = MemoireDepot()
    res = traiter_fil(fil, "contact@societe-demo.test", LIEN, "Démo", maintenant=datetime(2026, 12, 20, tzinfo=timezone.utc))
    d.poser(res.plan)
    FauxPont.envois = []
    monkeypatch.setattr(main, "_depot", d)
    monkeypatch.setattr(main, "_pont", FauxPont())
    monkeypatch.setenv("MESSAGERIE_JETON_OPERATEUR", "jeton-epreuve")
    return TestClient(main.app), res.brouillon


def test_liste(client):
    c, b = client
    assert c.get("/messagerie/actions-requises").json()[0]["brouillons"] == [b.id]


def test_trois_verrous(client, monkeypatch):
    c, b = client
    corps = {"sha256_texte": main.empreinte(b.texte_propose), "valide_par": "fondateur"}
    url = f"/messagerie/valider-envoi/{b.id}"
    assert c.post(url, json=corps).status_code == 401                                         # 1. pas de jeton
    h = {"X-Operateur-Jeton": "jeton-epreuve"}
    monkeypatch.delenv("MESSAGERIE_ENVOI_ACTIF", raising=False)
    assert c.post(url, json=corps, headers=h).status_code == 423                              # 2. interrupteur fermé
    monkeypatch.setenv("MESSAGERIE_ENVOI_ACTIF", "1")
    assert c.post(url, json={**corps, "sha256_texte": "0" * 64}, headers=h).status_code == 409  # 3. texte non relu
    assert FauxPont.envois == []
    r = c.post(url, json=corps, headers=h)
    assert r.status_code == 200 and r.json()["statut"] == "VALIDE_ENVOYE" and len(FauxPont.envois) == 1
    assert c.post(url, json=corps, headers=h).status_code == 409                              # jamais deux fois


def test_contrat_openapi_versionne():
    fichier = Path(__file__).resolve().parents[1] / "openapi.json"
    assert json.loads(fichier.read_text(encoding="utf-8")) == main.app.openapi(), "openapi.json périmé : le régénérer"
