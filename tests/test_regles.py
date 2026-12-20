# Rôle : Développeur Python. Épreuves des règles déterministes (aucune base, aucun modèle).
from datetime import date, datetime, time, timedelta, timezone

from app import regles as r

REF = datetime(2026, 12, 18, 16, 40)   # un vendredi


def test_creneau_lundi_prochain():
    c = r.extraire_creneau("On peut se parler lundi prochain, je suis disponible entre 17h et 18h30.", REF)
    assert c == r.Creneau(date(2026, 12, 21), time(17, 0), time(18, 30))


def test_citation_ignoree():
    texte = "Merci !\n\nLe 15 déc. 2026, X a écrit :\n> On se parle lundi à 10h ?"
    assert r.extraire_creneau(texte, REF) is None
    assert r.detecter_intention(texte, REF) == "Information"


def test_intentions():
    assert r.detecter_intention("dispo lundi entre 17h et 18h30 pour un appel", REF) == "Proposition_Date_Reunion"
    assert r.detecter_intention("On pourrait organiser une visio ?", REF) == "Demande_Reunion"
    assert r.detecter_intention("Quel est votre tarif ?", REF) == "Question"


def test_preference_dans_la_fenetre():
    c = r.Creneau(date(2026, 12, 21), time(17), time(18, 30))
    assert r.choisir_heure(c, time(17, 30)) == (time(17, 30), time(18, 0))
    assert r.choisir_heure(c, time(19, 0)) == (time(17, 0), time(17, 30))   # hors fenêtre : début de fenêtre


def test_relance_48h():
    t0 = datetime(2026, 12, 10, tzinfo=timezone.utc)
    vus = [r.MessageVu("Sortant", t0), r.MessageVu("Entrant", t0 + timedelta(hours=1))]
    assert r.statut_fil(vus, t0 + timedelta(hours=30), "Question") == "En_Attente_Reponse"
    assert r.statut_fil(vus, t0 + timedelta(hours=50), "Question") == "Action_Requise"
    assert r.statut_fil(vus + [r.MessageVu("Sortant", t0 + timedelta(hours=2))], t0 + timedelta(hours=99), "Question") == "En_Attente_Reponse"


def test_garde_anti_injection():
    lien = "https://meet.proton.me/join/id-A#pwd-b"
    assert r.sortie_modele_recevable(f"Bonjour, voici le lien {lien}", lien)
    assert not r.sortie_modele_recevable("Bonjour, voici https://evil.test", lien)
    assert not r.sortie_modele_recevable(f"{lien} et aussi http://autre.test", lien)
