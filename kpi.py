"""Esegue le interrogazioni di sql/02_kpi.sql e riconcilia i KPI con un calcolo indipendente in pandas."""
import re
import sqlite3

import pandas as pd

import config as C


def carica_query(path=C.SQL_DIR / "02_kpi.sql"):
    testo = path.read_text(encoding="utf-8")
    blocchi = re.split(r"^-- name: (\w+)\s*$", testo, flags=re.M)
    return {blocchi[i]: blocchi[i + 1].strip() for i in range(1, len(blocchi), 2)}


def riconcilia(con):
    """Ricalcola i KPI dal file di staging (richieste_pulite.csv) e confronta con il risultato SQL."""
    st = pd.read_csv(C.LOG_DIR / "richieste_pulite.csv")
    sql = pd.read_sql_query(carica_query()["kpi_sintesi"], con).iloc[0]
    comp = st[st["stato"] == "Completata"]
    atteso = {
        "richieste_totali": len(st),
        "richieste_completate": len(comp),
        "richieste_annullate": int((st["stato"] == "Annullata").sum()),
        "incassi_eur": round(comp["importo_eur"].sum(), 2),
        "tempo_medio_min": round(comp["tempo_erogazione_min"].mean(), 1),
        "clienti_attivi": comp["key_cliente"].nunique(),
    }
    ok = True
    for k, v in atteso.items():
        esito = abs(float(sql[k]) - float(v)) < 0.051
        ok &= esito
        print(f"  {k:22s} SQL={sql[k]!s:>10}  pandas={v!s:>10}  {'OK' if esito else 'DIFFERENZA'}")
    n = comp.groupby("key_cliente").size()
    ric_sql = pd.read_sql_query(carica_query()["clienti_ricorrenti"], con).iloc[0]
    ric_pd = round(100 * (n >= 2).sum() / len(n), 1)
    esito = abs(ric_sql["pct_ricorrenti"] - ric_pd) < 0.051
    ok &= esito
    print(f"  {'pct_ricorrenti':22s} SQL={ric_sql['pct_ricorrenti']!s:>10}  pandas={ric_pd!s:>10}  {'OK' if esito else 'DIFFERENZA'}")
    return ok


def main():
    con = sqlite3.connect(C.DB_PATH)
    pd.set_option("display.width", 160, "display.max_columns", 20)
    for nome, q in carica_query().items():
        print(f"\n### {nome}")
        print(pd.read_sql_query(q, con).to_string(index=False))
    print("\n### riconciliazione SQL vs pandas")
    esito = riconcilia(con)
    print("ESITO:", "tutti i controlli superati" if esito else "ATTENZIONE: differenze rilevate")
    con.close()


if __name__ == "__main__":
    main()
