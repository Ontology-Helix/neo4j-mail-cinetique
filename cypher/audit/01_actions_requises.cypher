// Rôle : Administrateur de bases. Audit de plan de la règle R2 : l'index fil_statut doit être utilisé (NodeIndexSeek).
// État : NON JOUÉ (aucune instance d'épreuve démarrée pour ce dépôt au 2026-12-20).
PROFILE
MATCH (f:FilDiscussion) WHERE f.statut_suivi IN ['Action_Requise', 'Reunion_A_Planifier']
RETURN f.thread_id, f.sujet;
