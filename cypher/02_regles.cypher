// Rôle : Ingénieur de données + Ingénieur de contexte. Règles déterministes jouées en base (paramétrées, idempotentes).

// Règle R1 — relance : dernier message ENTRANT depuis plus de $heures h, sans SORTANT ultérieur ⇒ Action_Requise.
MATCH (f:FilDiscussion)<-[:APPARTIENT_A_FIL]-(m:Message)
WITH f, m ORDER BY m.horodatage DESC
WITH f, collect(m)[0] AS dernier
WHERE dernier.sens = 'Entrant'
  AND dernier.horodatage < datetime($maintenant) - duration({hours: $heures})
  AND f.statut_suivi IN ['En_Attente_Reponse', 'Action_Requise']
SET f.statut_suivi = 'Action_Requise'
RETURN f.thread_id AS thread_id;

// Règle R2 — fils à traiter, pour GET /messagerie/actions-requises (index fil_statut).
MATCH (f:FilDiscussion) WHERE f.statut_suivi IN ['Action_Requise', 'Reunion_A_Planifier']
OPTIONAL MATCH (f)-[:A_BROUILLON_PROPOSE]->(b:BrouillonGenere {statut_validation: 'A_VALIDER'})
WITH f, collect(b.id) AS brouillons
RETURN f.thread_id AS thread_id, f.sujet AS sujet, f.statut_suivi AS statut, brouillons
ORDER BY f.derniere_activite DESC;
