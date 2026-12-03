"""Parametri condivisi dal prototipo Svelto (PW21). Nessun dato personale."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "warehouse" / "svelto_dwh.db"
SQL_DIR = ROOT / "sql"
LOG_DIR = ROOT / "data" / "warehouse"

SEED = 42
PERIODO_INIZIO = "2026-01-01"   # primo giorno dei dati simulati
PERIODO_FINE = "2026-06-30"     # ultimo giorno dei dati simulati

N_CLIENTI = 480
N_FORNITORI = 300
N_OPERATORI = 340
N_RICHIESTE = 580               # richieste uniche (prima dei duplicati iniettati)

ZONE = ["Centro", "Nord", "Sud", "Est", "Ovest"]

# categoria -> (peso, tipo attivita' operatore, importo medio, tempo medio erogazione in minuti)
CATEGORIE = {
    "Pulizie":                      (0.30, "Addetto pulizie",  55.0, 120),
    "Riparazioni":                  (0.22, "Tecnico riparatore", 85.0, 95),
    "Commissioni e consegne":       (0.24, "Corriere",         18.0, 45),
    "Assistenza informatica":       (0.10, "Tecnico IT",       70.0, 70),
    "Traslochi e piccoli trasporti": (0.14, "Addetto trasporti", 140.0, 180),
}

# un servizio e' "in ritardo" se il tempo supera il tempo di riferimento della categoria x questo fattore
FATTORE_SOGLIA_RITARDO = 1.30
