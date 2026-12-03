"""Dashboard interattiva Svelto (Streamlit + Plotly) sul data warehouse SQLite.

Avvio:  streamlit run src/dashboard.py
Filtri: periodo, zona, categoria di servizio (anche via parametri URL, es. ?zona=Centro&dal=2026-04-01).
"""
import sqlite3
from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import config as C

BLU, ARANCIO, GRIGLIA, INCHIOSTRO, MUTO = "#2a78d6", "#eb6834", "#e1e0d9", "#0b0b0b", "#52514e"
SEQ = [[0, "#cde2fb"], [0.5, "#5598e7"], [1, "#0d366b"]]
FASCE = ["Notte (00-05)", "Mattina (06-11)", "Pomeriggio (12-17)", "Sera (18-23)"]

st.set_page_config(page_title="Svelto - Dashboard", layout="wide")
st.markdown("""<style>
.block-container{padding-top:2.2rem;padding-bottom:1rem;max-width:1400px}
div[data-testid="stMetric"]{background:#fcfcfb;border:1px solid #e1e0d9;border-radius:10px;padding:10px 14px}
div[data-testid="stMetricValue"]{font-size:1.6rem}
h1{font-size:1.6rem!important;margin-bottom:0!important}
</style>""", unsafe_allow_html=True)


@st.cache_resource
def connessione():
    return sqlite3.connect(C.DB_PATH, check_same_thread=False)


def q(sql, params):
    return pd.read_sql_query(sql, connessione(), params=params)


@st.cache_data
def opzioni():
    zone = q("SELECT DISTINCT zona FROM dim_cliente ORDER BY zona", ())["zona"].tolist()
    cat = q("SELECT DISTINCT categoria_servizio FROM dim_fornitore ORDER BY 1", ())["categoria_servizio"].tolist()
    lim = q("SELECT MIN(data) AS a, MAX(data) AS b FROM dim_tempo", ()).iloc[0]
    return zone, cat, date.fromisoformat(lim["a"]), date.fromisoformat(lim["b"])


zone_all, cat_all, d_min, d_max = opzioni()
qp = st.query_params
zone_def = [z for z in qp.get_all("zona") if z in zone_all] or zone_all
cat_def = [c for c in qp.get_all("categoria") if c in cat_all] or cat_all
try:
    dal_def = date.fromisoformat(qp.get("dal", d_min.isoformat()))
    al_def = date.fromisoformat(qp.get("al", d_max.isoformat()))
except ValueError:
    dal_def, al_def = d_min, d_max

st.title("Svelto S.r.l. - Cruscotto operativo")
st.caption("Dati sintetici (nessuna informazione personale) - data warehouse a stella su SQLite")

with st.sidebar:
    st.header("Filtri")
    periodo = st.date_input("Periodo", value=(dal_def, al_def), min_value=d_min, max_value=d_max)
    zone = st.multiselect("Zona", zone_all, default=zone_def)
    cats = st.multiselect("Categoria di servizio", cat_all, default=cat_def)

if not (isinstance(periodo, tuple) and len(periodo) == 2):
    st.info("Seleziona la data finale del periodo.")
    st.stop()
if not zone or not cats:
    st.warning("Seleziona almeno una zona e una categoria.")
    st.stop()

# clausola di filtro condivisa da tutte le interrogazioni (parametri legati, nessuna concatenazione di valori)
FROM = """FROM fact_richieste f
JOIN dim_tempo t ON t.key_tempo = f.key_tempo
JOIN dim_cliente c ON c.key_cliente = f.key_cliente
JOIN dim_fornitore d ON d.key_fornitore = f.key_fornitore"""
WHERE = f"""WHERE t.data BETWEEN ? AND ?
  AND c.zona IN ({','.join('?' * len(zone))})
  AND d.categoria_servizio IN ({','.join('?' * len(cats))})"""
P = (periodo[0].isoformat(), periodo[1].isoformat(), *zone, *cats)

k = q(f"""SELECT COUNT(*) AS n, COALESCE(SUM(f.flag_completata),0) AS compl, COALESCE(SUM(f.flag_annullata),0) AS ann,
 COALESCE(SUM(CASE WHEN f.flag_completata=1 THEN f.importo_eur END),0) AS incassi,
 AVG(f.tempo_erogazione_min) AS tempo, COALESCE(SUM(f.flag_ritardo),0) AS rit,
 COUNT(DISTINCT CASE WHEN f.flag_completata=1 THEN f.key_cliente END) AS attivi {FROM} {WHERE}""", P).iloc[0]
ric = q(f"""SELECT COUNT(*) AS attivi, COALESCE(SUM(n>=2),0) AS ricorrenti FROM (
 SELECT f.key_cliente, COUNT(*) AS n {FROM} {WHERE} AND f.flag_completata=1 GROUP BY f.key_cliente)""", P).iloc[0]

if k["n"] == 0:
    st.warning("Nessuna richiesta con i filtri selezionati.")
    st.stop()

pct = lambda a, b: f"{100 * a / b:.1f}%" if b else "n.d."
c = st.columns(4)
c[0].metric("Richieste totali", f"{int(k['n']):,}".replace(",", "."))
c[1].metric("Incassi", f"{k['incassi']:,.0f} €".replace(",", "."))
c[2].metric("Tempo medio di erogazione", f"{k['tempo']:.0f} min" if pd.notna(k["tempo"]) else "n.d.")
c[3].metric("Clienti attivi", int(k["attivi"]))
c = st.columns(4)
c[0].metric("Richieste annullate", pct(k["ann"], k["n"]))
c[1].metric("Servizi in ritardo", pct(k["rit"], k["compl"]))
c[2].metric("Clienti che tornano", pct(ric["ricorrenti"], ric["attivi"]))
c[3].metric("Ticket medio", f"{k['incassi'] / k['compl']:.0f} €" if k["compl"] else "n.d.")


def stile(fig, h=300, legenda=False):
    fig.update_layout(height=h, margin=dict(l=8, r=8, t=40, b=8), paper_bgcolor="#fcfcfb", plot_bgcolor="#fcfcfb",
                      font=dict(family="system-ui, Segoe UI, sans-serif", size=12, color=MUTO),
                      title=dict(x=0.01, font=dict(size=14, color=INCHIOSTRO)), showlegend=legenda,
                      legend=dict(orientation="h", y=1.14, x=1, xanchor="right"), bargap=0.35)
    fig.update_xaxes(gridcolor=GRIGLIA, linecolor="#c3c2b7", zeroline=False)
    fig.update_yaxes(gridcolor=GRIGLIA, linecolor="#c3c2b7", zeroline=False)
    return fig


# --- andamento settimanale
w = q(f"""SELECT date(t.data, '-' || (t.giorno_settimana - 1) || ' days') AS settimana,
 SUM(f.flag_completata) AS completate, SUM(f.flag_annullata) AS annullate {FROM} {WHERE} GROUP BY settimana ORDER BY settimana""", P)
fig = go.Figure()
fig.add_bar(x=w["settimana"], y=w["completate"], name="Completate", marker_color=BLU)
fig.add_bar(x=w["settimana"], y=w["annullate"], name="Annullate", marker_color=ARANCIO)
fig.update_layout(barmode="stack", title="Andamento settimanale delle richieste (inizio settimana)")
fig.update_xaxes(tickformat="%d/%m", type="date")
fig.update_traces(marker_line_color="#fcfcfb", marker_line_width=2)
st.plotly_chart(stile(fig, 300, True), use_container_width=True)

col = st.columns(3)
z = q(f"""SELECT c.zona, COUNT(*) AS richieste,
 COALESCE(SUM(CASE WHEN f.flag_completata=1 THEN f.importo_eur END),0) AS incassi {FROM} {WHERE} GROUP BY c.zona""", P)
fig = go.Figure(go.Bar(x=z.sort_values("richieste")["richieste"], y=z.sort_values("richieste")["zona"], orientation="h", marker_color=BLU,
                       hovertemplate="%{y}: %{x} richieste<extra></extra>"))
col[0].plotly_chart(stile(fig.update_layout(title="Richieste per zona")), use_container_width=True)
fig = go.Figure(go.Bar(x=z.sort_values("incassi")["incassi"], y=z.sort_values("incassi")["zona"], orientation="h", marker_color=BLU,
                       hovertemplate="%{y}: %{x:,.0f} €<extra></extra>"))
col[1].plotly_chart(stile(fig.update_layout(title="Incassi per zona (€)")), use_container_width=True)
cg = q(f"""SELECT d.categoria_servizio AS categoria, COUNT(*) AS richieste {FROM} {WHERE} GROUP BY d.categoria_servizio ORDER BY richieste""", P)
fig = go.Figure(go.Bar(x=cg["richieste"], y=cg["categoria"], orientation="h", marker_color=BLU,
                       hovertemplate="%{y}: %{x} richieste<extra></extra>"))
col[2].plotly_chart(stile(fig.update_layout(title="Richieste per categoria di servizio")), use_container_width=True)

col = st.columns([1, 1])
t5 = q(f"""SELECT d.nome, SUM(CASE WHEN f.flag_completata=1 THEN f.importo_eur END) AS incassi {FROM} {WHERE}
 GROUP BY d.key_fornitore HAVING incassi IS NOT NULL ORDER BY incassi DESC LIMIT 5""", P).iloc[::-1]
fig = go.Figure(go.Bar(x=t5["incassi"], y=t5["nome"], orientation="h", marker_color=BLU,
                       hovertemplate="%{y}: %{x:,.0f} €<extra></extra>"))
col[0].plotly_chart(stile(fig.update_layout(title="Primi cinque fornitori per incassi (€)")), use_container_width=True)
hm = q(f"""SELECT t.giorno_settimana AS g, t.fascia_oraria AS fascia, COUNT(*) AS n {FROM} {WHERE} GROUP BY g, fascia""", P)
gnomi = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
mat = hm.pivot(index="fascia", columns="g", values="n").reindex(index=FASCE, columns=range(1, 8)).fillna(0)
fig = go.Figure(go.Heatmap(z=mat.values, x=gnomi, y=FASCE, colorscale=SEQ, xgap=2, ygap=2, colorbar=dict(thickness=10),
                           hovertemplate="%{x} - %{y}: %{z} richieste<extra></extra>"))
fig.update_yaxes(autorange="reversed")
col[1].plotly_chart(stile(fig.update_layout(title="Richieste per giorno e fascia oraria")), use_container_width=True)
