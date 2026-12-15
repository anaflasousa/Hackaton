"""EcoPred – interface em Streamlit. Rodar com: streamlit run app.py"""
import altair as alt
import pandas as pd
import streamlit as st

import motor as m

st.set_page_config(page_title="EcoPred", page_icon="⚡", layout="wide")
st.markdown(
    "<style>h1 span{color:#f5b301} h1{border-left:6px solid #f5b301;padding-left:12px}</style>",
    unsafe_allow_html=True,
)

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


st.markdown(f"# Eco<span>Pred</span>", unsafe_allow_html=True)
est = D["estab"]
st.caption(f"{est['nome']} · {est['tipo']} · {est['area']} m²")
st.caption("Valores são estimativas baseadas nos dados informados, não medições. Nenhum dado pessoal da fatura é pedido ou guardado.")

abas = st.tabs(["Visão geral", "Meus equipamentos", "Histórico e contas", "Diagnóstico", "Simulador", "Assistente"])

# ---------------------------------------------------------------- VISÃO GERAL
with abas[0]:
    if not D["equip"] or not D["contas"]:
        st.info("Cadastre equipamentos e contas para ver o painel.")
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
            alt.Chart(df).mark_bar(color="#f5b301").encode(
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
        graf = base.mark_line(color="#1e3a8a", strokeWidth=3, point=True)
        if p:
            pf = pd.DataFrame([{"m": "Prev.", "kwh": p["p"], "lo": p["lo"], "hi": p["hi"]}])
            graf += alt.Chart(pf).mark_rule(color="#f5b301", strokeWidth=10, opacity=0.4).encode(
                x=alt.X("m:N", sort=ordem), y="lo:Q", y2="hi:Q")
            graf += alt.Chart(pf).mark_point(color="#b45309", size=120, filled=True).encode(x=alt.X("m:N", sort=ordem), y="kwh:Q")
        st.altair_chart(graf, use_container_width=True)
        st.caption(f"Ponto laranja: projeção linear do próximo mês ({K(p['p'])}); a faixa mostra a incerteza. É uma projeção do passado, não uma garantia."
                   if p else "Cadastre 3 ou mais meses para ver a previsão.")

# ---------------------------------------------------------------- DIAGNÓSTICO
with abas[3]:
    if not D["equip"] or not D["contas"]:
        st.info("Cadastre equipamentos e contas para ver o diagnóstico.")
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
            st.info("Nenhuma ação encontrada para os tipos cadastrados.")
        else:
            chave = {"Maior economia": ("Economia/mês (R$)", False), "Menor investimento": ("Investimento (R$)", True),
                     "Menor tempo de retorno": ("Retorno (meses)", True)}[ordem]
            st.dataframe(ops.sort_values(chave[0], ascending=chave[1]), use_container_width=True, hide_index=True)
            st.caption(f"Economias calculadas com a tarifa efetiva ({R(m.tarifa(D['contas']))}/kWh) e as premissas descritas em cada ação. "
                       "São estimativas; retorno 0 significa sem investimento informado.")

# ---------------------------------------------------------------- SIMULADOR
with abas[4]:
    if not D["equip"]:
        st.info("Cadastre equipamentos para simular.")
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
    st.info(m.responder(q, D["equip"], D["contas"]))

with st.sidebar:
    st.header("Dados")
    st.caption("Ficam salvos neste computador, no arquivo dados.json.")
    if st.button("Restaurar dados de exemplo"):
        st.session_state.dados = m.restaurar()
        st.rerun()