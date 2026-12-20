# neo4j-mail-cinetique — Système ontologique de gouvernance de messagerie et d'agenda

> Rôles Neo4j : Ingénieur de contexte, Développeur Python, Ingénieur de données. Certification visée : Neo4j & Generative AI.

## 1. Ce que le module démontre
Les fils de courriel deviennent un graphe (contacts, fils, messages, réunions, brouillons). Des règles **déterministes** détectent
les fils oubliés et les propositions de réunion, puis préparent une réponse avec le lien de visio. **Aucun courriel ne part sans
un humain** : l'agent dépose un brouillon, et seule une route validée par un opérateur peut envoyer, avec une preuve d'audit en graphe.

## 2. Pourquoi ce modèle de graphe
```
(:Contact)-[:A_ENVOYE]->(:Message)-[:APPARTIENT_A_FIL]->(:FilDiscussion)
(:FilDiscussion)-[:NECESSITE_REUNION]->(:ReunionVisio)
(:FilDiscussion)-[:A_BROUILLON_PROPOSE]->(:BrouillonGenere)-[:PROPOSE_REUNION]->(:ReunionVisio)
(:BrouillonGenere)-[:A_ETE_ENVOYE]->(:PreuveEnvoi)
```
- **Le fil est un nœud**, pas une propriété du message : le statut de suivi (`En_Attente_Reponse`, `Action_Requise`,
  `Reunion_A_Planifier`, `Clos`) appartient à la conversation entière. On interroge les fils à traiter par un index sur ce statut.
- **La preuve d'envoi est un nœud séparé** : qui a validé, quand, et l'empreinte du texte envoyé. Elle se lit comme un journal
  d'audit, et le brouillon n'est jamais réécrit après envoi.
- **Écarté : stocker le corps des courriels.** Le graphe garde un résumé de 160 caractères au plus et l'intention détectée
  (minimisation RGPD). Le texte intégral reste dans la boîte chiffrée.
- **Écarté : laisser le modèle de langage décider.** Intention, créneau, destinataire et lien sont calculés par `app/regles.py`.
  Le modèle (Ollama local, optionnel) ne fait que reformuler, et sa sortie est rejetée si elle touche au lien ou en ajoute un.

## 3. Les pièges évités
- **Injection de prompt par courriel** : le texte reçu est encadré comme donnée. Toute reformulation qui change le lien ou ajoute
  une URL est rejetée (`sortie_modele_recevable`, épreuve `test_modele_ne_peut_pas_changer_le_lien`).
- **Envoi aveugle** : l'agent n'importe pas `smtplib` (épreuve AST `test_aucun_envoi_hors_validation`). L'envoi exige trois verrous
  (jeton d'opérateur, interrupteur `MESSAGERIE_ENVOI_ACTIF=1`, empreinte du texte relu), et un brouillon ne part jamais deux fois.
- **Relire sa propre citation** : « Le … a écrit : » et les lignes `>` sont retirés avant détection, sinon notre proposition citée
  serait prise pour celle du correspondant.
- **Doublons** : MERGE sur la seule clé contrainte (`email`, `thread_id`, `message_id`, `id`). Rejouer donne le même graphe
  (épreuve `test_idempotence`).
- **Certificat de Bridge** : il est auto-signé. On l'accepte uniquement sur `127.0.0.1`, tout autre hôte est refusé par son nom.
- **Lien de visio partagé** : une salle fixe (`PROTON_MEET_ROOM_URL`) sert de repli. En usage réel, on préfère une réunion Meet
  par rendez-vous : un lien fixe envoyé à plusieurs correspondants ouvre la même salle à tous.

## 4. Comment le lancer
```bash
python data/generer_fil_demo.py                    # fil fictif
pytest -q                                          # épreuves (sans base, sans réseau)
cypher-shell -f cypher/01_mail_schema.cypher       # contraintes, sur une instance d'épreuve
cp .env.exemple .env                               # puis renseigner (jamais commité)
uvicorn app.main:app                               # API
python -m app.traiter_reel correspondant@exemple.test --heure 17:30 [--deposer]   # fil réel via Proton Mail Bridge
```
Pour Proton, **Proton Mail Bridge** doit tourner sur le poste : IMAP 1143, SMTP 1025, identifiants affichés par Bridge.
Proton chiffre de bout en bout et n'offre pas d'API REST de lecture. Bridge déchiffre localement, rien ne transite par un serveur tiers.
Le même pipeline marche sur Gmail ou Exchange en changeant l'adaptateur IMAP/SMTP.

## 5. Ce qui a été mesuré
- Épreuves pytest : voir l'historique des commits (compte relevé à chaque livraison).
- Graphe du fil fictif : **8 nœuds** (2 contacts, 3 messages, 1 fil, 1 réunion, 1 brouillon) et **9 relations**, identiques
  après deux passes (dépôt mémoire).
- Plan `PROFILE` de `cypher/audit/01_actions_requises.cypher` : **non joué** (aucune instance d'épreuve démarrée pour ce dépôt).
- Cas réel traité à la main le 2026-12-20 : une proposition « lundi entre 17 h et 18 h 30 » a donné une réunion Meet à
  17 h 30 – 18 h 00 et un brouillon dans Proton, non envoyé. Les données du correspondant ne sont pas dans ce dépôt.

## 6. Comment le présenter à un client
**Problème** : des demandes de rendez-vous restent sans réponse, et les créneaux proposés périment.
**Démonstration en 3 minutes** : `GET /messagerie/actions-requises` liste le fil à traiter, avec son brouillon prêt (créneau
choisi dans la fenêtre du correspondant, lien de visio inséré). L'opérateur relit, valide, et la preuve d'envoi apparaît dans le graphe.
**Gain** : non mesuré à ce jour ; on le chiffrera sur une boîte réelle (délai de réponse avant et après).

## 7. Trois questions d'entretien
1. **Pourquoi ne pas laisser le LLM envoyer directement ?** Un courriel entrant est une entrée non fiable : il peut contenir des
   instructions. Le modèle ne décide de rien, sa sortie est vérifiée, et l'envoi exige un humain qui confirme l'empreinte du texte lu.
2. **Pourquoi le fil est-il un nœud ?** Le statut de suivi appartient à la conversation. Un nœud indexé sur ce statut rend la
   liste des actions requises directe, sans regrouper les messages à chaque requête.
3. **Comment rester conforme au RGPD ?** On ne stocke ni corps de message ni pièce jointe : seulement un résumé court, l'intention
   et les métadonnées utiles. Les données réelles restent dans la boîte chiffrée et le graphe local, jamais dans le dépôt.
