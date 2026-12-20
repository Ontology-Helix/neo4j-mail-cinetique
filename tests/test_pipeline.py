# Rôle : Développeur Python + Ingénieur de contexte. Pipeline complet sur le fil fictif, dépôt mémoire.
import ast
from datetime import datetime, time, timezone
from pathlib import Path

from app.agent_messagerie import traiter_fil
from app.depot import MemoireDepot

from .conftest import LIEN

MAINTENANT = datetime(2026, 12, 20, 13, 0, tzinfo=timezone.utc)


def _traiter(fil, **kw):
    return traiter_fil(fil, "contact@societe-demo.test", LIEN, "L'équipe Démo", maintenant=MAINTENANT, **kw)


def test_reunion_et_brouillon(fil):
    res = _traiter(fil, preference=time(17, 30))
    assert res.intention == "Proposition_Date_Reunion" and res.fil.statut_suivi == "Reunion_A_Planifier"
    assert res.reunion.date_proposee.isoformat().startswith("2026-12-21T17:30")
    assert LIEN in res.brouillon.texte_propose and "17 h 30 – 18 h 00" in res.brouillon.texte_propose
    assert res.brouillon.destinataire == "conseil@cabinet-exemple.test" and res.brouillon.statut_validation == "A_VALIDER"


def test_idempotence(fil):
    d = MemoireDepot()
    d.poser(_traiter(fil).plan)
    avant = (len(d.noeuds), len(d.relations))
    d.poser(_traiter(fil).plan)
    assert (len(d.noeuds), len(d.relations)) == avant
    assert avant == (3 + 3 + 1 + 2, 3 + 3 + 3)      # 2 contacts uniques ⇒ 8 nœuds ; voir README §5


def test_actions_requises(fil):
    d = MemoireDepot()
    res = _traiter(fil)
    d.poser(res.plan)
    [a] = d.actions_requises()
    assert a["statut"] == "Reunion_A_Planifier" and a["brouillons"] == [res.brouillon.id]


def test_aucun_texte_integral_stocke(fil):
    res = _traiter(fil)
    for n in res.plan.noeuds:
        if n.__primarylabel__ == "Message":
            assert len(n.resume_fait) <= 160 and ">" not in n.resume_fait


def test_modele_ne_peut_pas_changer_le_lien(fil):
    piege = lambda texte, lien, recu: ("Cliquez ici : https://piege.test", True)
    res = _traiter(fil, reformuler=piege)
    assert LIEN in res.brouillon.texte_propose and "piege" not in res.brouillon.texte_propose
    assert res.brouillon.cree_par == "regles"


def test_aucun_envoi_hors_validation():
    """L'agent n'importe pas smtplib et n'appelle jamais .envoyer : seule app/main.py le fait."""
    racine = Path(__file__).resolve().parents[1] / "app"
    for f in racine.glob("*.py"):
        arbre = ast.parse(f.read_text(encoding="utf-8"))
        appels = {n.func.attr for n in ast.walk(arbre) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
        imports = {a.name for n in ast.walk(arbre) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        if f.name not in ("main.py", "pont_bridge.py"):
            assert "envoyer" not in appels and "send_message" not in appels and "smtplib" not in imports, f.name
