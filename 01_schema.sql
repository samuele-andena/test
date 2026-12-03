-- Schema a stella del data warehouse "Svelto" (SQLite)
-- Tabella dei fatti: fact_richieste (una riga per richiesta)
-- Dimensioni: dim_cliente, dim_fornitore, dim_operatore, dim_tempo
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS fact_richieste;
DROP TABLE IF EXISTS dim_cliente;
DROP TABLE IF EXISTS dim_fornitore;
DROP TABLE IF EXISTS dim_operatore;
DROP TABLE IF EXISTS dim_tempo;

CREATE TABLE dim_cliente (
    key_cliente      INTEGER PRIMARY KEY,          -- chiave surrogata
    id_cliente       TEXT NOT NULL UNIQUE,         -- chiave di business
    zona             TEXT NOT NULL,
    data_iscrizione  TEXT NOT NULL                 -- formato ISO AAAA-MM-GG
);

CREATE TABLE dim_fornitore (
    key_fornitore       INTEGER PRIMARY KEY,
    id_fornitore        TEXT NOT NULL UNIQUE,
    nome                TEXT NOT NULL,
    categoria_servizio  TEXT NOT NULL,
    zona                TEXT NOT NULL
);

CREATE TABLE dim_operatore (
    key_operatore  INTEGER PRIMARY KEY,
    id_operatore   TEXT NOT NULL UNIQUE,
    zona           TEXT NOT NULL,
    tipo_attivita  TEXT NOT NULL
);

CREATE TABLE dim_tempo (                            -- granularita': un'ora
    key_tempo        INTEGER PRIMARY KEY,          -- AAAAMMGGHH
    data             TEXT NOT NULL,                -- AAAA-MM-GG
    ora              INTEGER NOT NULL CHECK (ora BETWEEN 0 AND 23),
    fascia_oraria    TEXT NOT NULL,
    anno             INTEGER NOT NULL,
    trimestre        INTEGER NOT NULL,
    mese             INTEGER NOT NULL,
    nome_mese        TEXT NOT NULL,
    settimana_iso    INTEGER NOT NULL,
    giorno_settimana INTEGER NOT NULL,             -- 1 = lunedi' ... 7 = domenica
    nome_giorno      TEXT NOT NULL,
    is_weekend       INTEGER NOT NULL CHECK (is_weekend IN (0, 1))
);

CREATE TABLE fact_richieste (
    id_richiesta          TEXT PRIMARY KEY,         -- dimensione degenere
    key_cliente           INTEGER NOT NULL REFERENCES dim_cliente(key_cliente),
    key_fornitore         INTEGER NOT NULL REFERENCES dim_fornitore(key_fornitore),
    key_operatore         INTEGER NOT NULL REFERENCES dim_operatore(key_operatore),
    key_tempo             INTEGER NOT NULL REFERENCES dim_tempo(key_tempo),
    importo_eur           REAL    NOT NULL CHECK (importo_eur >= 0),
    tempo_erogazione_min  INTEGER,                  -- NULL se annullata
    stato                 TEXT NOT NULL CHECK (stato IN ('Completata', 'Annullata')),
    flag_completata       INTEGER NOT NULL CHECK (flag_completata IN (0, 1)),
    flag_annullata        INTEGER NOT NULL CHECK (flag_annullata IN (0, 1)),
    flag_ritardo          INTEGER NOT NULL CHECK (flag_ritardo IN (0, 1))
);

CREATE INDEX ix_fact_cliente   ON fact_richieste(key_cliente);
CREATE INDEX ix_fact_fornitore ON fact_richieste(key_fornitore);
CREATE INDEX ix_fact_operatore ON fact_richieste(key_operatore);
CREATE INDEX ix_fact_tempo     ON fact_richieste(key_tempo);
