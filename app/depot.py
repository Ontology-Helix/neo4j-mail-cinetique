# Rôle : Développeur Python + Ingénieur de données. Persistance derrière une interface unique : Neo4j (Neontology, MERGE)
# en production, mémoire pour les épreuves sans base. Les deux respectent le même contrat (tests/test_pipeline.py).
"""Dépôt du graphe de messagerie. Neo4jDepot : MERGE sur la seule clé contrainte, requêtes paramétrées."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from . import mail_ontology as mo

REGLES = Path(__file__).resolve().parents[1] / "cypher" / "02_regles.cypher"
SCHEMA = Path(__file__).resolve().parents[1] / "cypher" / "01_mail_schema.cypher"


class Depot(Protocol):
    def poser(self, plan: "Plan") -> None: ...
    def brouillon(self, brouillon_id: str) -> mo.BrouillonGenereNode | None: ...
    def actions_requises(self) -> list[dict]: ...
    def marquer_envoye(self, brouillon_id: str, preuve: mo.PreuveEnvoiNode) -> None: ...


class Plan:
    """Ce que le pipeline a décidé pour un fil : nœuds et relations à poser, tout ensemble ou rien."""
    def __init__(self) -> None:
        self.noeuds: list = []
        self.relations: list = []


class MemoireDepot:
    def __init__(self) -> None:
        self.noeuds: dict[tuple[str, str], object] = {}
        self.relations: set[tuple[str, str, str]] = set()

    @staticmethod
    def _cle(n) -> tuple[str, str]:
        return n.__primarylabel__, getattr(n, n.__primaryproperty__)

    def poser(self, plan: Plan) -> None:
        for n in plan.noeuds:                      # MERGE : la clé décide, rejouer ne duplique rien
            self.noeuds[self._cle(n)] = n
        for r in plan.relations:
            self.relations.add((r.__relationshiptype__, self._cle(r.source)[1], self._cle(r.target)[1]))

    def brouillon(self, brouillon_id: str):
        return self.noeuds.get(("BrouillonGenere", brouillon_id))

    def actions_requises(self) -> list[dict]:
        sortie = []
        for (label, cle), n in self.noeuds.items():
            if label == "FilDiscussion" and n.statut_suivi in ("Action_Requise", "Reunion_A_Planifier"):
                bs = [b for (t, f, b) in self.relations if t == "A_BROUILLON_PROPOSE" and f == cle
                      and self.noeuds[("BrouillonGenere", b)].statut_validation == "A_VALIDER"]
                sortie.append({"thread_id": cle, "sujet": n.sujet, "statut": n.statut_suivi, "brouillons": sorted(bs)})
        return sortie

    def marquer_envoye(self, brouillon_id: str, preuve) -> None:
        b = self.noeuds[("BrouillonGenere", brouillon_id)]
        self.noeuds[("BrouillonGenere", brouillon_id)] = b.model_copy(update={"statut_validation": "VALIDE_ENVOYE"})
        self.noeuds[self._cle(preuve)] = preuve
        self.relations.add(("A_ETE_ENVOYE", brouillon_id, preuve.id))


class Neo4jDepot:
    """Connexion par NEO4J_URI / NEO4J_USERNAME / NEO4J_PASSWORD (environnement, jamais en dur)."""
    def __init__(self) -> None:
        from neontology import GraphConnection, init_neontology
        init_neontology()
        self.gc = GraphConnection()
        for ordre in SCHEMA.read_text(encoding="utf-8").split(";"):
            lignes = [l for l in ordre.splitlines() if l.strip() and not l.strip().startswith("//")]
            if lignes:
                self.gc.evaluate_query_single("\n".join(lignes))
        blocs = [b for b in REGLES.read_text(encoding="utf-8").split(";") if "MATCH" in b]
        self._r2 = blocs[1]

    def poser(self, plan: Plan) -> None:
        for n in plan.noeuds:
            n.merge()
        for r in plan.relations:
            r.merge()

    def brouillon(self, brouillon_id: str):
        return mo.BrouillonGenereNode.match(brouillon_id)

    def actions_requises(self) -> list[dict]:
        res = self.gc.evaluate_query(self._r2, {})
        return [dict(r) for r in res.records_raw] if hasattr(res, "records_raw") else [dict(r) for r in res]

    def marquer_envoye(self, brouillon_id: str, preuve) -> None:
        b = self.brouillon(brouillon_id)
        b.statut_validation = "VALIDE_ENVOYE"
        b.merge()
        preuve.merge()
        mo.AEteEnvoye(source=b, target=preuve).merge()
