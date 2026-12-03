"""Generatore di dati sintetici per la startup di fantasia 'Svelto S.r.l.'.

Produce quattro file CSV in data/raw/: clienti, fornitori, operatori, richieste.
I dati sono interamente inventati. Al loro interno vengono introdotti, in modo
controllato e riproducibile (seed fisso), alcuni difetti tipici dei dati reali
(maiuscole incoerenti, formati di data misti, decimali con la virgola, duplicati,
valori mancanti, riferimenti a clienti inesistenti) che la procedura ETL dovra' gestire.
"""
import numpy as np
import pandas as pd

import config as C

rng = np.random.default_rng(C.SEED)

NOMI_PARTNER = ["Aurora", "Delta", "Nova", "Stella", "Alba", "Vega", "Orione", "Atlante", "Zefiro",
                "Onda", "Faro", "Quercia", "Cometa", "Ponte", "Borgo", "Lume", "Meridiana", "Tramonto",
                "Libeccio", "Prisma", "Aliante", "Veliero", "Girasole", "Cedro", "Mistral"]
SUFFISSI = {"Pulizie": "Pulizie", "Riparazioni": "Servizi Tecnici", "Commissioni e consegne": "Express",
            "Assistenza informatica": "IT Service", "Traslochi e piccoli trasporti": "Trasporti"}


def genera_clienti():
    inizio, fine = pd.Timestamp("2025-10-01"), pd.Timestamp(C.PERIODO_FINE) - pd.Timedelta(days=5)
    giorni = (fine - inizio).days
    # iscrizioni crescenti nel tempo (startup in crescita): densita' proporzionale a (1 + 2*t)
    t = np.sort(rng.beta(1.6, 1.0, C.N_CLIENTI))
    date = inizio + pd.to_timedelta((t * giorni).astype(int), unit="D")
    zone = rng.choice(C.ZONE, C.N_CLIENTI, p=[0.28, 0.20, 0.18, 0.17, 0.17])
    df = pd.DataFrame({"id_cliente": [f"C{n:04d}" for n in range(1, C.N_CLIENTI + 1)],
                       "zona": zone, "data_iscrizione": date})
    return df


def genera_fornitori():
    cats = list(C.CATEGORIE)
    pesi = np.array([C.CATEGORIE[c][0] for c in cats])
    categorie = rng.choice(cats, C.N_FORNITORI, p=pesi / pesi.sum())
    zone = rng.choice(C.ZONE, C.N_FORNITORI, p=[0.28, 0.20, 0.18, 0.17, 0.17])
    nomi = [f"{rng.choice(NOMI_PARTNER)} {SUFFISSI[c]}" for c in categorie]
    # rende univoci i nomi aggiungendo la sede
    nomi = [f"{n} {z}" for n, z in zip(nomi, zone)]
    return pd.DataFrame({"id_fornitore": [f"F{n:04d}" for n in range(1, C.N_FORNITORI + 1)],
                         "nome": nomi, "categoria_servizio": categorie, "zona": zone})


def genera_operatori():
    tipi = {v[1]: k for k, v in C.CATEGORIE.items()}
    cats = list(C.CATEGORIE)
    pesi = np.array([C.CATEGORIE[c][0] for c in cats])
    tipo = [C.CATEGORIE[c][1] for c in rng.choice(cats, C.N_OPERATORI, p=pesi / pesi.sum())]
    zone = rng.choice(C.ZONE, C.N_OPERATORI, p=[0.26, 0.20, 0.18, 0.18, 0.18])
    return pd.DataFrame({"id_operatore": [f"O{n:04d}" for n in range(1, C.N_OPERATORI + 1)],
                         "zona": zone, "tipo_attivita": tipo})


def genera_richieste(clienti, fornitori, operatori):
    giorni = pd.date_range(C.PERIODO_INIZIO, C.PERIODO_FINE, freq="D")
    n_g = len(giorni)
    crescita = 1.0 + 1.6 * np.arange(n_g) / n_g                       # volumi in crescita
    peso_dow = np.array([1.00, 1.00, 1.05, 1.05, 1.15, 1.30, 0.70])  # lun..dom
    peso_giorno = crescita * peso_dow[giorni.dayofweek]
    peso_giorno = peso_giorno / peso_giorno.sum()
    peso_ora = np.array([0.1, 0.05, 0.05, 0.05, 0.1, 0.3, 0.9, 2.2, 3.4, 3.6, 2.8, 2.2, 2.4, 2.6, 2.4,
                         2.2, 2.6, 3.4, 4.0, 3.5, 2.4, 1.4, 0.6, 0.3])
    peso_ora = peso_ora / peso_ora.sum()

    cats = list(C.CATEGORIE)
    p_cat = np.array([C.CATEGORIE[c][0] for c in cats])
    p_cat = p_cat / p_cat.sum()

    # propensione del cliente a ordinare (coda pesante: pochi clienti molto attivi)
    prop = rng.gamma(0.55, 1.0, len(clienti))
    zona_cl = clienti["zona"].to_numpy()
    iscr = clienti["data_iscrizione"].to_numpy()

    # popolarita' dei partner e degli operatori (distribuzione asimmetrica)
    pop_f = rng.pareto(1.6, len(fornitori)) + 0.2
    pop_o = rng.pareto(1.8, len(operatori)) + 0.2

    f_cat = fornitori["categoria_servizio"].to_numpy()
    f_zona = fornitori["zona"].to_numpy()
    o_tipo = operatori["tipo_attivita"].to_numpy()
    o_zona = operatori["zona"].to_numpy()

    righe = []
    for k in range(C.N_RICHIESTE):
        g = rng.choice(n_g, p=peso_giorno)
        ora = rng.choice(24, p=peso_ora)
        minuto = int(rng.integers(0, 60))
        dt = giorni[g] + pd.Timedelta(hours=int(ora), minutes=minuto)

        # cliente: solo chi e' gia' iscritto, pesato per propensione
        ok = iscr <= np.datetime64(dt.normalize())
        pw = prop * ok
        i_cl = rng.choice(len(clienti), p=pw / pw.sum())
        zona = zona_cl[i_cl]

        cat = rng.choice(cats, p=p_cat)
        tipo = C.CATEGORIE[cat][1]
        # fornitore: stessa categoria, preferibilmente della stessa zona
        m = (f_cat == cat)
        m_z = m & (f_zona == zona)
        base = m_z if (m_z.any() and rng.random() < 0.80) else m
        pf = pop_f * base
        i_f = rng.choice(len(fornitori), p=pf / pf.sum())
        # operatore: stesso tipo di attivita', preferibilmente della stessa zona
        m = (o_tipo == tipo)
        m_z = m & (o_zona == zona)
        base = m_z if (m_z.any() and rng.random() < 0.85) else m
        po = pop_o * base
        i_o = rng.choice(len(operatori), p=po / po.sum())

        imp_medio, t_medio = C.CATEGORIE[cat][2], C.CATEGORIE[cat][3]
        importo = float(np.clip(rng.lognormal(np.log(imp_medio), 0.35), 8, None))
        # tempo di erogazione con rumore; piu' lento nelle ore di punta serali e con ritardi occasionali
        tempo = t_medio * rng.lognormal(0, 0.18)
        if ora in (18, 19, 20):
            tempo *= 1.12
        if rng.random() < 0.10:
            tempo *= rng.uniform(1.5, 2.3)
        p_annull = 0.07 + (0.04 if dt.dayofweek >= 5 else 0) + (0.03 if ora >= 20 else 0)
        annullata = rng.random() < p_annull
        righe.append({
            "id_richiesta": f"R{k + 1:05d}",
            "id_cliente": clienti.at[i_cl, "id_cliente"],
            "id_fornitore": fornitori.at[i_f, "id_fornitore"],
            "id_operatore": operatori.at[i_o, "id_operatore"],
            "data_ora": dt,
            "importo": round(importo, 2),
            "tempo_erogazione_min": np.nan if annullata else int(round(tempo)),
            "stato": "Annullata" if annullata else "Completata",
        })
    df = pd.DataFrame(righe).sort_values("data_ora").reset_index(drop=True)
    df["id_richiesta"] = [f"R{n:05d}" for n in range(1, len(df) + 1)]
    return df


def inietta_difetti(clienti, fornitori, richieste):
    """Rende 'sporchi' i dati in modo controllato; restituisce tre DataFrame di testo."""
    cl, fo, ri = clienti.copy(), fornitori.copy(), richieste.copy()

    # --- clienti: zona con maiuscole/spazi incoerenti, date in due formati
    cl["data_iscrizione"] = cl["data_iscrizione"].dt.strftime("%Y-%m-%d")
    idx = rng.choice(len(cl), int(0.06 * len(cl)), replace=False)
    cl.loc[idx, "zona"] = [rng.choice([z.upper(), " " + z.lower() + " ", z.lower()]) for z in cl.loc[idx, "zona"]]
    idx = rng.choice(len(cl), int(0.05 * len(cl)), replace=False)
    cl.loc[idx, "data_iscrizione"] = pd.to_datetime(cl.loc[idx, "data_iscrizione"]).dt.strftime("%d/%m/%Y")

    # --- fornitori: categoria scritta in modo difforme
    idx = rng.choice(len(fo), int(0.05 * len(fo)), replace=False)
    fo.loc[idx, "categoria_servizio"] = [rng.choice([c.upper(), c.lower() + " "]) for c in fo.loc[idx, "categoria_servizio"]]

    # --- richieste
    ri["data_ora"] = ri["data_ora"].dt.strftime("%Y-%m-%d %H:%M")
    idx = rng.choice(len(ri), int(0.05 * len(ri)), replace=False)
    ri.loc[idx, "data_ora"] = pd.to_datetime(ri.loc[idx, "data_ora"]).dt.strftime("%d/%m/%Y %H:%M")
    ri["importo"] = ri["importo"].map(lambda x: f"{x:.2f}")
    idx = rng.choice(len(ri), int(0.05 * len(ri)), replace=False)
    ri.loc[idx, "importo"] = ri.loc[idx, "importo"].str.replace(".", ",", regex=False)
    ri["tempo_erogazione_min"] = ri["tempo_erogazione_min"].map(lambda x: "" if pd.isna(x) else str(int(x)))

    completate = ri.index[ri["stato"] == "Completata"].to_numpy()
    # importo mancante su alcune richieste completate
    ri.loc[rng.choice(completate, 6, replace=False), "importo"] = ""
    # tempi non validi (zero o negativi) su alcune richieste completate
    ri.loc[rng.choice(completate, 4, replace=False), "tempo_erogazione_min"] = ["0", "-15", "0", "-40"]
    # richieste che puntano a clienti inesistenti
    ri.loc[rng.choice(len(ri), 3, replace=False), "id_cliente"] = ["C9001", "C9002", "C9003"]
    # duplicati esatti (righe esportate due volte)
    dup = ri.sample(14, random_state=C.SEED)
    ri = pd.concat([ri, dup]).sample(frac=1, random_state=C.SEED).reset_index(drop=True)
    return cl, fo, ri


def main():
    C.RAW_DIR.mkdir(parents=True, exist_ok=True)
    clienti = genera_clienti()
    fornitori = genera_fornitori()
    operatori = genera_operatori()
    richieste = genera_richieste(clienti, fornitori, operatori)
    cl, fo, ri = inietta_difetti(clienti, fornitori, richieste)
    cl.to_csv(C.RAW_DIR / "clienti.csv", index=False)
    fo.to_csv(C.RAW_DIR / "fornitori.csv", index=False)
    operatori.to_csv(C.RAW_DIR / "operatori.csv", index=False)
    ri.to_csv(C.RAW_DIR / "richieste.csv", index=False)
    for nome, df in [("clienti", cl), ("fornitori", fo), ("operatori", operatori), ("richieste", ri)]:
        print(f"{nome:10s} {len(df):4d} righe -> data/raw/{nome}.csv")


if __name__ == "__main__":
    main()
