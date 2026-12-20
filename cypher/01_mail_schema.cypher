// Rôle : Ingénieur de données. Contraintes d'unicité AVANT tout chargement : une clé métier par label.
// Démontre : le graphe de messagerie ne peut pas contenir deux fois le même contact, fil, message, réunion ou brouillon.
CREATE CONSTRAINT contact_email IF NOT EXISTS FOR (n:Contact) REQUIRE n.email IS UNIQUE;
CREATE CONSTRAINT fil_thread IF NOT EXISTS FOR (n:FilDiscussion) REQUIRE n.thread_id IS UNIQUE;
CREATE CONSTRAINT message_id IF NOT EXISTS FOR (n:Message) REQUIRE n.message_id IS UNIQUE;
CREATE CONSTRAINT reunion_id IF NOT EXISTS FOR (n:ReunionVisio) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT brouillon_id IF NOT EXISTS FOR (n:BrouillonGenere) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT envoi_id IF NOT EXISTS FOR (n:PreuveEnvoi) REQUIRE n.id IS UNIQUE;
CREATE INDEX fil_statut IF NOT EXISTS FOR (n:FilDiscussion) ON (n.statut_suivi);
