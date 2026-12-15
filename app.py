"""Economiq – interface em Streamlit. Rodar com: streamlit run app.py"""
import base64
import os

import altair as alt
import pandas as pd
import streamlit as st

import motor as m

AQUI = os.path.dirname(os.path.abspath(__file__))


def _b64(nome):
    """Lê uma imagem da pasta do app e devolve em base64 (para usar no HTML)."""
    try:
        with open(os.path.join(AQUI, nome), "rb") as f:
            return base64.b64encode(f.read()).decode()
    except OSError:
        return ""


try:
    from PIL import Image
    ICONE = Image.open(os.path.join(AQUI, "favicon.png"))
except Exception:
    ICONE = "⚡"

st.set_page_config(page_title="Economiq", page_icon=ICONE, layout="wide")

# ------------------------------------------------------------------ ESTILO
CSS = """
<style>
:root{--ac:#0b6b35;--sv:#15803d;--hi:#8fe32a;--br:#d3e3d8;--ok:#e3f4e8;--mu:#4a6355;--tx:#0d2518}
.block-container{padding-top:1.2rem;padding-bottom:2rem;max-width:1700px;padding-left:3rem;padding-right:3rem}
header[data-testid="stHeader"]{background:transparent}

/* Cabeçalho da marca */
.eq-hero{position:relative;overflow:hidden;display:flex;align-items:center;gap:16px;flex-wrap:wrap;
  padding:20px 22px;border-radius:20px;color:#fff;margin-bottom:18px;
  background:linear-gradient(135deg,#032012 0%,#0a4f27 55%,#11743a 100%);
  box-shadow:0 8px 24px rgba(6,40,20,.18)}
.eq-hero::before{content:"";position:absolute;right:-80px;top:-100px;width:300px;height:300px;border-radius:50%;
  background:radial-gradient(circle,rgba(143,227,42,.35),rgba(143,227,42,0) 65%);pointer-events:none}
.eq-logo{flex:none;width:64px;height:64px;border-radius:18px;background:#f7f7f7;display:grid;place-items:center;
  box-shadow:0 6px 18px rgba(0,0,0,.28);position:relative}
.eq-logo img{width:46px;height:46px;display:block}
.eq-brand{position:relative;flex:1;min-width:220px}
.eq-title{font-size:2.1rem;font-weight:800;line-height:1.1;letter-spacing:-.03em;color:#fff;margin:0}
.eq-title span{color:var(--hi)}
.eq-line{margin:4px 0 0;font-size:.95rem;color:rgba(255,255,255,.9)}
.eq-chip{display:inline-block;margin-top:10px;padding:4px 12px;border-radius:99px;font-size:.82rem;
  background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.25);color:#fff}

/* Abas em pílula */
.stTabs [data-baseweb="tab-list"]{gap:8px;border-bottom:0;overflow-x:auto;padding-bottom:6px}
.stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"]{display:none}
.stTabs button[data-baseweb="tab"]{background:#fff;border:1px solid var(--br);border-radius:99px;
  padding:8px 18px;height:auto;min-height:44px;transition:border-color .15s,background .15s}
.stTabs button[data-baseweb="tab"]:hover{border-color:var(--ac)}
.stTabs button[data-baseweb="tab"][aria-selected="true"]{background:var(--ac);border-color:var(--ac);
  box-shadow:0 4px 12px rgba(11,107,53,.3)}
.stTabs button[data-baseweb="tab"][aria-selected="true"] *{color:#fff!important;font-weight:700}

/* Cartões de métricas */
[data-testid="stMetric"]{background:#fff;border:1px solid var(--br);border-top:4px solid var(--hi);
  border-radius:16px;padding:14px 16px;box-shadow:0 1px 2px rgba(6,40,20,.06),0 8px 22px rgba(6,40,20,.07)}
[data-testid="stMetricValue"]{color:var(--ac);font-weight:800;letter-spacing:-.02em}
[data-testid="stMetricLabel"] p{color:var(--mu);font-weight:600}

/* Títulos de seção com detalhe verde */
.stMarkdown h2,.stMarkdown h3{letter-spacing:-.01em}
.stMarkdown h3::before{content:"";display:inline-block;width:5px;height:1em;border-radius:3px;margin-right:8px;
  vertical-align:-.12em;background:linear-gradient(var(--hi),var(--sv))}

/* Alertas */
[data-testid="stAlert"]{border-radius:14px}

/* Tabelas, botões, barra lateral */
[data-testid="stDataFrame"],[data-testid="stDataEditor"]{border-radius:14px;overflow:hidden;border:1px solid var(--br)}
.stButton>button{border-radius:12px;min-height:44px;font-weight:600;border:1px solid var(--br)}
.stButton>button:hover{border-color:var(--ac);color:var(--ac)}
[data-testid="stSidebar"]{border-right:1px solid var(--br)}
:focus-visible{outline:3px solid var(--hi)!important;outline-offset:2px}

/* Gráficos em cartão */
div[data-testid="stVegaLiteChart"],div[data-testid="stArrowVegaLiteChart"],div[data-testid="stAltairChart"]{
  background:#fff;border:1px solid var(--br);border-radius:16px;padding:14px;
  box-shadow:0 1px 2px rgba(6,40,20,.06),0 8px 22px rgba(6,40,20,.07)}

/* Barra lateral da marca */
[data-testid="stSidebar"]{background:linear-gradient(180deg,#032012 0%,#0a4f27 100%);border-right:0}
[data-testid="stSidebar"] :is(p,span,h1,h2,h3,h4,label,li,div){color:#fff}
[data-testid="stSidebar"] .stButton>button{background:rgba(255,255,255,.12);color:#fff;border:1px solid rgba(255,255,255,.4);width:100%}
[data-testid="stSidebar"] .stButton>button:hover{background:rgba(255,255,255,.22);color:#fff;border-color:#fff}
.sb-brand{display:flex;align-items:center;gap:12px;margin:4px 0 18px}
.sb-brand .eq-logo{width:52px;height:52px;border-radius:15px}
.sb-brand .eq-logo img{width:38px;height:38px}
.sb-name{font-size:1.5rem;font-weight:800;letter-spacing:-.03em;line-height:1.1}
.sb-name span{color:var(--hi)!important}
.sb-sub{font-size:.8rem;opacity:.85}
.sb-h{font-size:.74rem;text-transform:uppercase;letter-spacing:.08em;font-weight:700;margin:20px 0 8px;opacity:.8}
.sb-ods{display:flex;flex-direction:column;gap:6px}
.sb-ods span{padding:6px 12px;border-radius:12px;font-size:.8rem;color:#1a1a1a!important}
.sb-ods span b,.sb-ods span *{color:#1a1a1a!important}
.sb-steps{margin:0;padding-left:1.1rem;font-size:.86rem;line-height:1.6}

/* Rodapé */
.eq-foot{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:30px;padding:18px 22px;border-radius:16px;
  background:#fff;border:1px solid var(--br);border-left:5px solid var(--hi);font-size:.85rem;color:var(--mu);line-height:1.5}
.eq-foot b{display:block;color:var(--ac);font-size:.9rem;margin-bottom:2px}
@media(max-width:700px){.eq-foot{grid-template-columns:1fr}.block-container{padding-left:1rem;padding-right:1rem}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def info(msg):
    """Caixa informativa verde (combina com a paleta)."""
    st.success(msg, icon="💡")

if "dados" not in st.session_state:
    st.session_state.dados = m.carregar()
D = st.session_state.dados


def R(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def K(v):
    return f"{v:,.0f} kWh".replace(",", ".")


def limpar(df, campos, numericos):
    """Converte a tabela editada em lista de dicionários, ignorando linhas incompletas."""
    out = []
    for r in df.to_dict("records"):
        if any(pd.isna(r.get(c)) or r.get(c) == "" for c in campos):
            continue
        for c in numericos:
            r[c] = float(r[c]) if c != "q" and c != "d" else int(r[c])
        out.append({c: r[c] for c in campos})
    return out


est = D["estab"]
_logo = _b64("logo.png")
_img = f'<img src="data:image/png;base64,{_logo}" alt="">' if _logo else "⚡"
st.markdown(
    f'<div class="eq-hero"><div class="eq-logo">{_img}</div>'
    '<div class="eq-brand"><div class="eq-title" role="heading" aria-level="1">Econo<span>miq</span></div>'
    '<p class="eq-line">Diagnóstico e otimização energética para pequenos negócios</p>'
    f'<span class="eq-chip">{est["nome"]} · {est["tipo"]} · {est["area"]} m²</span></div></div>',
    unsafe_allow_html=True,
)
st.caption("Valores são estimativas baseadas nos dados informados, não medições. Nenhum dado pessoal da fatura é pedido ou guardado.")

abas = st.tabs(["Visão geral", "Meus equipamentos", "Histórico e contas", "Diagnóstico", "Simulador", "Assistente"])

# ---------------------------------------------------------------- VISÃO GERAL
with abas[0]:
    if not D["equip"] or not D["contas"]:
        info("Cadastre equipamentos e contas para ver o painel.")
    else:
        c = D["contas"][-1]
        T = m.total_est(D["equip"])
        p = m.previsao(D["contas"])
        v = m.variacao(D["contas"])
        a, b, c3, d = st.columns(4)
        a.metric("Consumo da última conta", K(c["kwh"]), f"{v:+.1f}% vs mês anterior" if v is not None else None, delta_color="inverse")
        b.metric("Gasto da última conta", R(c["v"]), f"Tarifa efetiva: {R(m.tarifa(D['contas']))}/kWh", delta_color="off")
        c3.metric("Estimado pelos equipamentos", K(T))
        d.metric("Previsão do próximo mês", K(p["p"]) if p else "–",
                 f"Faixa: {K(p['lo'])} a {K(p['hi'])}" if p else "Cadastre 3+ meses", delta_color="off")
        st.subheader("Alertas")
        for al in m.alertas(D["equip"], D["contas"])[:3]:
            msg = f"**{al['titulo']}**  \n{al['texto']}  \nConfiança {al['conf'].lower()}."
            (st.success if al["info"] else st.warning)(msg)
        st.subheader("Participação no consumo estimado")
        df = pd.DataFrame([{"Equipamento": e["nome"], "kWh": m.kwh_eq(e), "%": m.kwh_eq(e) / T * 100} for e in D["equip"]])
        st.altair_chart(
            alt.Chart(df).mark_bar(color="#15803d", cornerRadiusEnd=5).encode(
                x=alt.X("kWh:Q", title="kWh/mês"), y=alt.Y("Equipamento:N", sort="-x", title=None),
                tooltip=["Equipamento", alt.Tooltip("kWh:Q", format=".0f"), alt.Tooltip("%:Q", format=".0f")]),
            use_container_width=True)

# ---------------------------------------------------------------- EQUIPAMENTOS
with abas[1]:
    st.subheader("Inventário de equipamentos")
    st.caption("Consumo = potência × quantidade × horas/dia × dias/mês ÷ 1000. Adicione linhas no fim da tabela; para remover, selecione a linha e aperte Delete.")
    df = pd.DataFrame(D["equip"])
    ed = st.data_editor(
        df, num_rows="dynamic", use_container_width=True, key="ed_equip",
        column_config={
            "nome": st.column_config.TextColumn("Equipamento", required=True),
            "w": st.column_config.NumberColumn("Potência (W)", min_value=1, required=True),
            "q": st.column_config.NumberColumn("Qtd", min_value=1, step=1, required=True),
            "h": st.column_config.NumberColumn("Horas/dia", min_value=0, max_value=24, step=0.5, required=True),
            "d": st.column_config.NumberColumn("Dias/mês", min_value=1, max_value=31, step=1, required=True),
            "tipo": st.column_config.SelectboxColumn("Tipo", options=m.TIPOS, required=True),
        })
    D["equip"] = limpar(ed, ["nome", "w", "q", "h", "d", "tipo"], ["w", "q", "h", "d"])
    m.salvar(D)
    if D["equip"]:
        T = m.total_est(D["equip"])
        tab = pd.DataFrame([{"Equipamento": e["nome"], "kWh/mês": round(m.kwh_eq(e), 1),
                             "% do total": round(m.kwh_eq(e) / T * 100, 1)} for e in D["equip"]])
        st.dataframe(tab, use_container_width=True, hide_index=True)
        st.metric("Total estimado", K(T))
        st.caption("Ar-condicionado e refrigeradores variam durante o uso. Potência nominal × tempo é uma estimativa.")

# ---------------------------------------------------------------- HISTÓRICO
with abas[2]:
    st.subheader("Contas mensais")
    st.caption("Informe só o mês, o consumo em kWh e o valor pago. Não envie nome, endereço ou CPF/CNPJ da fatura.")
    dfc = pd.DataFrame(D["contas"])
    edc = st.data_editor(
        dfc, num_rows="dynamic", use_container_width=True, key="ed_contas",
        column_config={
            "m": st.column_config.TextColumn("Mês", required=True),
            "kwh": st.column_config.NumberColumn("Consumo (kWh)", min_value=1, required=True),
            "v": st.column_config.NumberColumn("Valor pago (R$)", min_value=1, format="%.2f", required=True),
        })
    D["contas"] = limpar(edc, ["m", "kwh", "v"], ["kwh", "v"])
    m.salvar(D)
    if D["contas"]:
        hist = pd.DataFrame(D["contas"])
        hist["Tarifa efetiva"] = (hist["v"] / hist["kwh"]).round(2)
        hist["Variação %"] = (hist["kwh"].pct_change() * 100).round(1)
        st.dataframe(hist.rename(columns={"m": "Mês", "kwh": "kWh", "v": "Valor (R$)"}), use_container_width=True, hide_index=True)
        st.caption("O valor total inclui impostos, bandeiras e outras cobranças; por isso a tarifa efetiva é maior que a tarifa só de energia.")
        p = m.previsao(D["contas"])
        ordem = [c["m"] for c in D["contas"]] + (["Prev."] if p else [])
        base = alt.Chart(pd.DataFrame(D["contas"])).encode(x=alt.X("m:N", sort=ordem, title="Mês"), y=alt.Y("kwh:Q", title="kWh", scale=alt.Scale(zero=False)))
        graf = base.mark_line(color="#0b6b35", strokeWidth=3, point=True)
        if p:
            pf = pd.DataFrame([{"m": "Prev.", "kwh": p["p"], "lo": p["lo"], "hi": p["hi"]}])
            graf += alt.Chart(pf).mark_rule(color="#8fe32a", strokeWidth=10, opacity=0.5).encode(
                x=alt.X("m:N", sort=ordem), y="lo:Q", y2="hi:Q")
            graf += alt.Chart(pf).mark_point(color="#b45309", size=120, filled=True).encode(x=alt.X("m:N", sort=ordem), y="kwh:Q")
        st.altair_chart(graf, use_container_width=True)
        st.caption(f"Ponto laranja: projeção linear do próximo mês ({K(p['p'])}); a faixa mostra a incerteza. É uma projeção do passado, não uma garantia."
                   if p else "Cadastre 3 ou mais meses para ver a previsão.")

# ---------------------------------------------------------------- DIAGNÓSTICO
with abas[3]:
    if not D["equip"] or not D["contas"]:
        info("Cadastre equipamentos e contas para ver o diagnóstico.")
    else:
        T, c = m.total_est(D["equip"]), D["contas"][-1]
        x, y, z = st.columns(3)
        x.metric("Estimado (equipamentos)", K(T))
        y.metric("Real (última conta)", K(c["kwh"]))
        z.metric("Diferença", f"{(T / c['kwh'] - 1) * 100:.0f}%")
        st.subheader("Alertas e possíveis oportunidades")
        for al in m.alertas(D["equip"], D["contas"]):
            msg = f"**{al['titulo']}**  \n{al['texto']}  \nConfiança {al['conf'].lower()}."
            (st.success if al["info"] else st.warning)(msg)
        st.caption("O sistema indica situações que merecem atenção. Não afirma desperdício com certeza.")
        st.subheader("Plano de ação: por onde começar")
        ordem = st.selectbox("Ordenar por", ["Maior economia", "Menor investimento", "Menor tempo de retorno"])
        ops = pd.DataFrame(m.oportunidades(D["equip"], D["contas"]))
        if ops.empty:
            info("Nenhuma ação encontrada para os tipos cadastrados.")
        else:
            chave = {"Maior economia": ("Economia/mês (R$)", False), "Menor investimento": ("Investimento (R$)", True),
                     "Menor tempo de retorno": ("Retorno (meses)", True)}[ordem]
            st.dataframe(ops.sort_values(chave[0], ascending=chave[1]), use_container_width=True, hide_index=True)
            st.caption(f"Economias calculadas com a tarifa efetiva ({R(m.tarifa(D['contas']))}/kWh) e as premissas descritas em cada ação. "
                       "São estimativas; retorno 0 significa sem investimento informado.")

# ---------------------------------------------------------------- SIMULADOR
with abas[4]:
    if not D["equip"]:
        info("Cadastre equipamentos para simular.")
    else:
        nomes = [e["nome"] for e in D["equip"]]
        esc = st.selectbox("Equipamento", nomes)
        e = D["equip"][nomes.index(esc)]
        c1, c2, c3 = st.columns(3)
        nw = c1.number_input("Nova potência por unidade (W)", min_value=0.0, value=float(e["w"]))
        nh = c2.number_input("Novas horas por dia", min_value=0.0, max_value=24.0, value=float(e["h"]), step=0.5)
        inv = c3.number_input("Custo da mudança (R$)", min_value=0.0, value=0.0)
        t = m.tarifa(D["contas"])
        s = m.simular(e, nw, nh, inv, t)
        a, b = st.columns(2)
        a.metric("Cenário atual", K(s["k0"]), R(s["custo0"]) + "/mês", delta_color="off")
        b.metric("Cenário hipotético", K(s["k1"]), R(s["custo1"]) + "/mês", delta_color="off")
        rotulo = "Economia" if s["eco"] >= 0 else "Aumento"
        st.success(f"{rotulo} estimado de {R(abs(s['eco']))}/mês ({K(abs(s['dk']))}).") if s["eco"] >= 0 else st.warning(f"{rotulo} estimado de {R(abs(s['eco']))}/mês ({K(abs(s['dk']))}).")
        if s["ret"]:
            st.write(f"Retorno do investimento em cerca de **{s['ret']:.1f} meses**.")
        elif s["dk"] > 0:
            st.write("Sem custo informado: retorno imediato.")
        st.caption(f"Usa a tarifa efetiva de {R(t)}/kWh e o consumo por potência nominal × tempo.")

# ---------------------------------------------------------------- ASSISTENTE
with abas[5]:
    st.subheader("Assistente energético")
    st.caption("Responde só com os números calculados pelo sistema. Quando falta informação, diz que não sabe.")
    q = st.radio("Pergunte:", m.PERGUNTAS)
    info(m.responder(q, D["equip"], D["contas"]))

with st.sidebar:
    st.markdown(
        f'<div class="sb-brand"><div class="eq-logo">{_img}</div>'
        '<div><div class="sb-name">Econo<span>miq</span></div><div class="sb-sub">Diagnóstico energético</div></div></div>'
        '<p class="sb-h">Como usar</p>'
        '<ol class="sb-steps"><li>Cadastre seus equipamentos</li><li>Informe de 4 a 6 contas de luz</li>'
        '<li>Veja o diagnóstico e os alertas</li><li>Simule mudanças e escolha por onde começar</li></ol>'
        '<p class="sb-h">Objetivos atendidos</p>'
        '<div class="sb-ods"><span><b>ODS 7</b> Energia limpa e acessível</span>'
        '<span><b>ODS 9</b> Inovação e infraestrutura</span>'
        '<span><b>ODS 11</b> Cidades sustentáveis</span></div>'
        '<p class="sb-h">Dados</p>',
        unsafe_allow_html=True,
    )
    st.caption("Ficam salvos neste computador, no arquivo dados.json.")
    if st.button("Restaurar dados de exemplo"):
        st.session_state.dados = m.restaurar()
        st.rerun()

# ---------------------------------------------------------------- RODAPÉ
st.markdown(
    '<div class="eq-foot">'
    '<div><b>Privacidade (LGPD)</b>Pedimos só kWh e valor pago, nunca nome, endereço ou CPF/CNPJ. '
    'Os dados ficam no seu computador.</div>'
    '<div><b>Transparência</b>Projeto desenvolvido com apoio de ferramentas de IA (Claude, da Anthropic), '
    'uso declarado conforme o edital do hackathon.</div></div>',
    unsafe_allow_html=True,
)