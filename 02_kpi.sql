-- Interrogazioni SQL sugli indicatori principali (periodo: intero archivio).
-- Definizioni: "incassi" = somma degli importi delle richieste Completate;
-- "cliente attivo" = cliente con almeno una richiesta Completata nel periodo;
-- "cliente ricorrente" = cliente attivo con almeno due richieste Completate nel periodo;
-- "ritardo" = tempo di erogazione > 1,30 x tempo di riferimento della categoria.

-- name: kpi_sintesi
SELECT COUNT(*)                                              AS richieste_totali,
       SUM(f.flag_completata)                                AS richieste_completate,
       SUM(f.flag_annullata)                                 AS richieste_annullate,
       ROUND(100.0 * SUM(f.flag_annullata) / COUNT(*), 1)    AS pct_annullate,
       ROUND(SUM(CASE WHEN f.flag_completata = 1 THEN f.importo_eur END), 2) AS incassi_eur,
       ROUND(AVG(CASE WHEN f.flag_completata = 1 THEN f.importo_eur END), 2) AS ticket_medio_eur,
       ROUND(AVG(f.tempo_erogazione_min), 1)                 AS tempo_medio_min,
       ROUND(100.0 * SUM(f.flag_ritardo) / SUM(f.flag_completata), 1) AS pct_ritardo,
       COUNT(DISTINCT CASE WHEN f.flag_completata = 1 THEN f.key_cliente END) AS clienti_attivi
FROM fact_richieste f;

-- name: clienti_ricorrenti
WITH per_cliente AS (
    SELECT key_cliente, COUNT(*) AS n
    FROM fact_richieste
    WHERE flag_completata = 1
    GROUP BY key_cliente
)
SELECT COUNT(*)                                        AS clienti_attivi,
       SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END)          AS clienti_ricorrenti,
       ROUND(100.0 * SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_ricorrenti
FROM per_cliente;

-- name: incassi_per_zona
SELECT c.zona,
       COUNT(*)                                        AS richieste,
       SUM(f.flag_completata)                          AS completate,
       ROUND(SUM(CASE WHEN f.flag_completata = 1 THEN f.importo_eur END), 2) AS incassi_eur,
       ROUND(AVG(f.tempo_erogazione_min), 1)           AS tempo_medio_min
FROM fact_richieste f
JOIN dim_cliente c ON c.key_cliente = f.key_cliente
GROUP BY c.zona
ORDER BY incassi_eur DESC;

-- name: richieste_per_categoria
SELECT d.categoria_servizio,
       COUNT(*)                                        AS richieste,
       ROUND(SUM(CASE WHEN f.flag_completata = 1 THEN f.importo_eur END), 2) AS incassi_eur,
       ROUND(AVG(CASE WHEN f.flag_completata = 1 THEN f.importo_eur END), 2) AS ticket_medio_eur,
       ROUND(AVG(f.tempo_erogazione_min), 1)           AS tempo_medio_min,
       ROUND(100.0 * SUM(f.flag_ritardo) / SUM(f.flag_completata), 1) AS pct_ritardo
FROM fact_richieste f
JOIN dim_fornitore d ON d.key_fornitore = f.key_fornitore
GROUP BY d.categoria_servizio
ORDER BY richieste DESC;

-- name: top5_fornitori
SELECT d.nome, d.categoria_servizio, d.zona,
       SUM(f.flag_completata)                          AS completate,
       ROUND(SUM(CASE WHEN f.flag_completata = 1 THEN f.importo_eur END), 2) AS incassi_eur
FROM fact_richieste f
JOIN dim_fornitore d ON d.key_fornitore = f.key_fornitore
GROUP BY d.key_fornitore
ORDER BY incassi_eur DESC
LIMIT 5;

-- name: richieste_per_mese
SELECT t.anno, t.mese, t.nome_mese,
       COUNT(*)                                        AS richieste,
       SUM(f.flag_completata)                          AS completate,
       ROUND(SUM(CASE WHEN f.flag_completata = 1 THEN f.importo_eur END), 2) AS incassi_eur
FROM fact_richieste f
JOIN dim_tempo t ON t.key_tempo = f.key_tempo
GROUP BY t.anno, t.mese
ORDER BY t.anno, t.mese;

-- name: richieste_per_fascia_oraria
SELECT t.fascia_oraria,
       COUNT(*)                                        AS richieste,
       ROUND(100.0 * SUM(f.flag_annullata) / COUNT(*), 1) AS pct_annullate,
       ROUND(AVG(f.tempo_erogazione_min), 1)           AS tempo_medio_min
FROM fact_richieste f
JOIN dim_tempo t ON t.key_tempo = f.key_tempo
GROUP BY t.fascia_oraria
ORDER BY MIN(t.ora);

-- name: richieste_per_giorno_settimana
SELECT t.giorno_settimana, t.nome_giorno,
       COUNT(*)                                        AS richieste,
       ROUND(100.0 * SUM(f.flag_annullata) / COUNT(*), 1) AS pct_annullate
FROM fact_richieste f
JOIN dim_tempo t ON t.key_tempo = f.key_tempo
GROUP BY t.giorno_settimana
ORDER BY t.giorno_settimana;

-- name: tipo_cliente_nuovo_vs_ricorrente
-- clienti attivi nel semestre ripartiti per numero di richieste completate (1, 2, 3 o piu')
WITH per_cliente AS (
    SELECT key_cliente, COUNT(*) AS n
    FROM fact_richieste WHERE flag_completata = 1 GROUP BY key_cliente
)
SELECT CASE WHEN n = 1 THEN '1 richiesta' WHEN n = 2 THEN '2 richieste' ELSE '3 o piu'' richieste' END AS fascia,
       COUNT(*) AS clienti
FROM per_cliente GROUP BY fascia ORDER BY MIN(n);
