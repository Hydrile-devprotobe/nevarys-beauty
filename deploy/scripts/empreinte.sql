-- Empreinte de la base : par table, nombre de lignes et condensé des lignes triées ; puis valeurs des séquences.
-- Deux bases au contenu identique donnent la même sortie (psql -At -F '|'). Aucune donnée n'est affichée.
-- À exécuter sans écritures concurrentes (services web et tâches arrêtés).
SET timezone = 'UTC';
SET datestyle = 'ISO';
SELECT format(
  'SELECT %L, count(*), coalesce(md5(string_agg(h, '''' ORDER BY h)), ''vide'') FROM (SELECT md5(t::text) AS h FROM %I.%I t) s;',
  tablename, schemaname, tablename)
FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename
\gexec
SELECT 'sequence:' || sequencename, coalesce(last_value::text, 'neuve') FROM pg_sequences WHERE schemaname = 'public' ORDER BY 1;
