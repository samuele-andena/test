"""Procedura ETL (Estrazione, Trasformazione, Caricamento) del prototipo Svelto.

Legge i quattro CSV in data/raw/, li pulisce e li uniforma, scarta in quarantena
le righe non valide (con il motivo), costruisce la dimensione Tempo e carica lo
schema a stella nel database SQLite data/warehouse/svelto_dwh.db.
Ogni esecuzione ricarica per intero il database (caricamento completo, idempotente).
"""
import json
import sqlite3

import pandas as pd

import config as C

MESI = ["", "gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
REF_TEMPO = {k: v[3] for k, v in C.CATEGORIE.items()}
log = {}          # contatori di qualita' scritti in data/warehouse/log_qualita.json
scarti = []       # righe di richieste scartate (con motivo)


# ------------------------------------------------------------------ EXTRACT
def estrai():
    leggi = lambda n: pd.read_csv(C.RAW_DIR / f"{n}.csv", dtype=str, keep_default_na=False)
    dati = {n: leggi(n) for n in ["clienti", "fornitori", "operatori", "richieste"]}
    for n, df in dati.items():
        log[f"{n}_righe_lette"] = len(df)
    return dati


# ---------------------------------------------------------------- TRANSFORM
def pulisci_testo(s):
    return s.str.strip()


def normalizza_valore(serie, ammessi):
    """Confronta ignorando maiuscole e spazi e restituisce la forma canonica (NaN se non ammesso)."""
    mappa = {v.lower(): v for v in ammessi}
    return serie.str.strip().str.lower().map(mappa)


def converti_data(serie, formati):
    out = pd.Series(pd.NaT, index=serie.index, dtype="datetime64[us]")
    for f in formati:
        da_fare = out.isna()
        out[da_fare] = pd.to_datetime(serie[da_fare], format=f, errors="coerce")
    return out


def trasforma_clienti(df):
    df = df.copy()
    df["id_cliente"] = pulisci_testo(df["id_cliente"])
    z0 = df["zona"].copy()
    df["zona"] = normalizza_valore(df["zona"], C.ZONE)
    log["clienti_zone_normalizzate"] = int((z0 != df["zona"]).sum())
    d0 = df["data_iscrizione"]
    df["data_iscrizione"] = converti_data(d0, ["%Y-%m-%d", "%d/%m/%Y"])
    log["clienti_date_formato_italiano"] = int(d0.str.contains("/").sum())
    prima = len(df)
    df = df.dropna(subset=["zona", "data_iscrizione"]).drop_duplicates("id_cliente")
    log["clienti_scartati"] = prima - len(df)
    return df.reset_index(drop=True)


def trasforma_fornitori(df):
    df = df.copy()
    for c in ["id_fornitore", "nome", "zona"]:
        df[c] = pulisci_testo(df[c])
    c0 = df["categoria_servizio"].copy()
    df["categoria_servizio"] = normalizza_valore(df["categoria_servizio"], list(C.CATEGORIE))
    log["fornitori_categorie_normalizzate"] = int((c0 != df["categoria_servizio"]).sum())
    df["zona"] = normalizza_valore(df["zona"], C.ZONE)
    prima = len(df)
    df = df.dropna(subset=["categoria_servizio", "zona"]).drop_duplicates("id_fornitore")
    log["fornitori_scartati"] = prima - len(df)
    return df.reset_index(drop=True)


def trasforma_operatori(df):
    df = df.copy()
    for c in ["id_operatore", "tipo_attivita", "zona"]:
        df[c] = pulisci_testo(df[c])
    df["zona"] = normalizza_valore(df["zona"], C.ZONE)
    prima = len(df)
    df = df.dropna(subset=["zona"]).drop_duplicates("id_operatore")
    log["operatori_scartati"] = prima - len(df)
    return df.reset_index(drop=True)


def trasforma_richieste(df, cl, fo, op):
    df = df.copy()
    for c in df.columns:
        df[c] = df[c].str.strip()
    # 1) duplicati esatti
    prima = len(df)
    df = df.drop_duplicates()
    log["richieste_duplicati_rimossi"] = prima - len(df)
    # 2) conversioni di tipo
    log["richieste_date_formato_italiano"] = int(df["data_ora"].str.contains("/").sum())
    df["data_ora"] = converti_data(df["data_ora"], ["%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"])
    log["richieste_importi_con_virgola"] = int(df["importo"].str.contains(",").sum())
    df["importo"] = pd.to_numeric(df["importo"].str.replace(",", ".", regex=False), errors="coerce")
    df["tempo_erogazione_min"] = pd.to_numeric(df["tempo_erogazione_min"], errors="coerce")

    # 3) regole di validita': ogni riga non valida riceve un motivo e va in quarantena
    motivo = pd.Series("", index=df.index)
    motivo[df["data_ora"].isna()] = "data non interpretabile"
    fuori = df["data_ora"].notna() & ((df["data_ora"] < C.PERIODO_INIZIO) |
                                       (df["data_ora"] >= pd.Timestamp(C.PERIODO_FINE) + pd.Timedelta(days=1)))
    motivo[fuori & (motivo == "")] = "data fuori periodo"
    motivo[(~df["stato"].isin(["Completata", "Annullata"])) & (motivo == "")] = "stato non ammesso"
    motivo[df["importo"].isna() & (motivo == "")] = "importo mancante"
    motivo[(df["importo"] < 0) & (motivo == "")] = "importo negativo"
    comp = df["stato"] == "Completata"
    motivo[comp & ((df["tempo_erogazione_min"].isna()) | (df["tempo_erogazione_min"] <= 0)) & (motivo == "")] = \
        "tempo di erogazione non valido"
    motivo[(~df["id_cliente"].isin(cl["id_cliente"])) & (motivo == "")] = "cliente inesistente"
    motivo[(~df["id_fornitore"].isin(fo["id_fornitore"])) & (motivo == "")] = "fornitore inesistente"
    motivo[(~df["id_operatore"].isin(op["id_operatore"])) & (motivo == "")] = "operatore inesistente"
    bad = motivo != ""
    q = df[bad].copy()
    q["motivo_scarto"] = motivo[bad]
    scarti.append(q)
    log["richieste_scartate"] = int(bad.sum())
    log["richieste_scartate_per_motivo"] = q["motivo_scarto"].value_counts().to_dict()
    return df[~bad].reset_index(drop=True)


def costruisci_dim_tempo():
    ore = pd.date_range(C.PERIODO_INIZIO, pd.Timestamp(C.PERIODO_FINE) + pd.Timedelta(hours=23), freq="h")
    def fascia(h):
        return "Notte (00-05)" if h < 6 else "Mattina (06-11)" if h < 12 else "Pomeriggio (12-17)" if h < 18 else "Sera (18-23)"
    t = pd.DataFrame({
        "key_tempo": ore.strftime("%Y%m%d%H").astype(int),
        "data": ore.strftime("%Y-%m-%d"),
        "ora": ore.hour,
        "fascia_oraria": [fascia(h) for h in ore.hour],
        "anno": ore.year,
        "trimestre": ore.quarter,
        "mese": ore.month,
        "nome_mese": [MESI[m] for m in ore.month],
        "settimana_iso": ore.isocalendar().week.to_numpy().astype(int),
        "giorno_settimana": ore.dayofweek + 1,
        "nome_giorno": [GIORNI[d] for d in ore.dayofweek],
        "is_weekend": (ore.dayofweek >= 5).astype(int),
    })
    return t


# --------------------------------------------------------------------- LOAD
def carica(cl, fo, op, ri, tempo):
    C.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if C.DB_PATH.exists():
        C.DB_PATH.unlink()
    con = sqlite3.connect(C.DB_PATH)
    con.executescript((C.SQL_DIR / "01_schema.sql").read_text(encoding="utf-8"))

    # chiavi surrogate: numerazione progressiva ordinata per chiave di business
    cl = cl.sort_values("id_cliente").reset_index(drop=True); cl.insert(0, "key_cliente", cl.index + 1)
    fo = fo.sort_values("id_fornitore").reset_index(drop=True); fo.insert(0, "key_fornitore", fo.index + 1)
    op = op.sort_values("id_operatore").reset_index(drop=True); op.insert(0, "key_operatore", op.index + 1)
    cl_db = cl.assign(data_iscrizione=cl["data_iscrizione"].dt.strftime("%Y-%m-%d"))
    cl_db.to_sql("dim_cliente", con, if_exists="append", index=False)
    fo.to_sql("dim_fornitore", con, if_exists="append", index=False)
    op.to_sql("dim_operatore", con, if_exists="append", index=False)
    tempo.to_sql("dim_tempo", con, if_exists="append", index=False)

    f = ri.merge(cl[["id_cliente", "key_cliente"]], on="id_cliente") \
          .merge(fo[["id_fornitore", "key_fornitore", "categoria_servizio"]], on="id_fornitore") \
          .merge(op[["id_operatore", "key_operatore"]], on="id_operatore")
    f["key_tempo"] = f["data_ora"].dt.strftime("%Y%m%d%H").astype(int)
    f["flag_completata"] = (f["stato"] == "Completata").astype(int)
    f["flag_annullata"] = (f["stato"] == "Annullata").astype(int)
    soglia = f["categoria_servizio"].map(REF_TEMPO) * C.FATTORE_SOGLIA_RITARDO
    f["flag_ritardo"] = ((f["flag_completata"] == 1) & (f["tempo_erogazione_min"] > soglia)).astype(int)
    f = f.rename(columns={"importo": "importo_eur"})
    cols = ["id_richiesta", "key_cliente", "key_fornitore", "key_operatore", "key_tempo", "importo_eur",
            "tempo_erogazione_min", "stato", "flag_completata", "flag_annullata", "flag_ritardo"]
    f[cols].to_sql("fact_richieste", con, if_exists="append", index=False)
    con.commit()

    # controlli di integrita' post-caricamento
    assert con.execute("PRAGMA foreign_key_check").fetchall() == [], "violazioni di chiave esterna"
    for t in ["dim_cliente", "dim_fornitore", "dim_operatore", "dim_tempo", "fact_richieste"]:
        log[f"db_{t}_righe"] = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    con.close()
    return f


def main():
    dati = estrai()
    cl = trasforma_clienti(dati["clienti"])
    fo = trasforma_fornitori(dati["fornitori"])
    op = trasforma_operatori(dati["operatori"])
    ri = trasforma_richieste(dati["richieste"], cl, fo, op)
    tempo = costruisci_dim_tempo()
    f = carica(cl, fo, op, ri, tempo)
    # livello di staging: copia pulita (usata anche per la riconciliazione dei KPI)
    f.to_csv(C.LOG_DIR / "richieste_pulite.csv", index=False)
    pd.concat(scarti).to_csv(C.LOG_DIR / "scarti_richieste.csv", index=False)
    (C.LOG_DIR / "log_qualita.json").write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(log, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
