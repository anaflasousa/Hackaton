"""Motor de cálculo do Economiq (sem interface).

Tudo aqui é cálculo e regras explícitas, sem IA inventando números.
Pessoa 1 pode melhorar este arquivo sem mexer no app.py.

CONTRATO COM A INTERFACE:
  - Campos de equipamento (equip): nome, w, q, h, d, tipo
  - Campos de conta (contas):      m, kwh, v
  - Funções usadas pelo app.py: carregar, salvar, restaurar, kwh_eq, total_est,
    tarifa, variacao, previsao, alertas, oportunidades, simular, responder,
    PERGUNTAS, TIPOS.  Assinaturas e chaves dos dicionários retornados foram
    mantidas; o que é novo só ADICIONA chaves/parâmetros opcionais.
"""
import json
import math
import os
from statistics import mean

ARQ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados.json")
TIPOS = ["outro", "led", "ac", "refrig", "forno"]

# ---------- LIMIARES DAS REGRAS (num lugar só, para ajustar fácil) ----------
LIM_VARIACAO = 10.0        # % de variação mês a mês que gera alerta
LIM_CONCILIACAO = 15.0     # % de diferença estimado x conta real tolerada
LIM_PARTICIPACAO = 30.0    # % do consumo estimado que torna um item "de maior peso"
LIM_TARIFA = 5.0           # % de alta da tarifa efetiva que gera alerta
LIM_PREVISAO = 10.0        # % de alta prevista que gera alerta
LED_JA_EFICIENTE_W = 15.0  # lâmpada até esta potência (W/unid.) já é considerada LED
PISO_FAIXA = 0.03          # a faixa da previsão nunca é menor que 3% do consumo recente
MIN_MESES_PREVISAO = 3

# ---------- DADOS DE EXEMPLO (padaria fictícia) ----------
EXEMPLO = {
    "estab": {"nome": "Padaria Exemplo – Parnamirim", "tipo": "Padaria", "area": 80},
    "equip": [
        {"nome": "Forno elétrico", "w": 3000, "q": 1, "h": 6, "d": 26, "tipo": "forno"},
        {"nome": "Ar-condicionado", "w": 1200, "q": 1, "h": 8, "d": 26, "tipo": "ac"},
        {"nome": "Refrigerador vitrine", "w": 250, "q": 2, "h": 10, "d": 30, "tipo": "refrig"},
        {"nome": "Freezer", "w": 200, "q": 1, "h": 12, "d": 30, "tipo": "refrig"},
        {"nome": "Lâmpadas fluorescentes", "w": 40, "q": 20, "h": 10, "d": 26, "tipo": "led"},
        {"nome": "Computador e caixa", "w": 150, "q": 2, "h": 10, "d": 26, "tipo": "outro"},
        {"nome": "Batedeira", "w": 500, "q": 1, "h": 3, "d": 26, "tipo": "outro"},
    ],
    "contas": [
        {"m": "Jul", "kwh": 1010, "v": 960},
        {"m": "Ago", "kwh": 1040, "v": 995},
        {"m": "Set", "kwh": 1080, "v": 1040},
        {"m": "Out", "kwh": 1100, "v": 1075},
        {"m": "Nov", "kwh": 1150, "v": 1130},
        {"m": "Dez", "kwh": 1290, "v": 1285},
    ],
}


def _padrao():
    return json.loads(json.dumps(EXEMPLO))


def carregar():
    """Lê dados.json (salvos localmente). Se não existir ou estiver quebrado, usa o exemplo.
    Se faltar alguma seção (estab/equip/contas), completa com a do exemplo."""
    try:
        with open(ARQ, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return _padrao()
    if not isinstance(d, dict):
        return _padrao()
    base = _padrao()
    for k in ("equip", "contas"):
        if not isinstance(d.get(k), list):
            d[k] = base[k]
    d["estab"] = {**base["estab"], **d["estab"]} if isinstance(d.get("estab"), dict) else base["estab"]
    return d


def salvar(dados):
    """Grava dados.json de forma atômica (arquivo temporário + troca), para não corromper."""
    tmp = ARQ + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
        os.replace(tmp, ARQ)
    except OSError:
        pass


def restaurar():
    d = _padrao()
    salvar(d)
    return d


# ---------- UTILITÁRIOS INTERNOS ----------
def _n(x, padrao=0.0):
    """Converte para número finito; qualquer coisa inválida (None, texto, NaN, inf) vira `padrao`."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return padrao
    return v if math.isfinite(v) else padrao


def _validas(contas):
    """Contas utilizáveis: kWh > 0 e valor >= 0, ambos numéricos. Mantém a ordem recebida."""
    out = []
    for c in contas or []:
        if not isinstance(c, dict):
            continue
        k, v = _n(c.get("kwh"), None), _n(c.get("v"), None)
        if k is None or v is None or k <= 0 or v < 0:
            continue
        out.append({"m": c.get("m", ""), "kwh": k, "v": v})
    return out


def _fmt(v, casas=0):
    """Número no padrão brasileiro (milhar com ponto, decimal com vírgula)."""
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _R(v):
    return "R$ " + _fmt(v, 2)


def _K(v):
    return _fmt(v, 0) + " kWh"


def _P(v, casas=0, sinal=False):
    s = f"{v:+.{casas}f}" if sinal else f"{v:.{casas}f}"
    return s.replace(".", ",") + "%"


def _nome(e):
    return str(e.get("nome") or "(sem nome)")


# ---------- CÁLCULOS BÁSICOS ----------
def kwh_eq(e):
    """Consumo mensal estimado = W × qtd × horas/dia × dias/mês ÷ 1000.
    Valores ausentes, inválidos ou negativos contam como 0."""
    w, q, h, d = (max(0.0, _n(e.get(k))) for k in ("w", "q", "h", "d"))
    return w * q * h * d / 1000


def total_est(equip):
    return sum(kwh_eq(e) for e in equip)


def participacao(e, equip):
    """% do consumo estimado total que o equipamento `e` representa (0 se o total for 0).
    Use no lugar de kwh_eq(e) / total * 100 para não dar divisão por zero."""
    t = total_est(equip)
    return kwh_eq(e) / t * 100 if t > 0 else 0.0


def tarifa(contas, ultimos=None):
    """Tarifa efetiva média = total pago ÷ total de kWh (R$/kWh).
    `ultimos=N` usa só as N contas mais recentes (padrão: todas)."""
    cs = _validas(contas)
    if ultimos:
        cs = cs[-int(ultimos):]
    k = sum(c["kwh"] for c in cs)
    return sum(c["v"] for c in cs) / k if k else 0.0


def variacao(contas):
    """Variação percentual do último mês contra o anterior (ou None)."""
    cs = _validas(contas)
    if len(cs) < 2:
        return None
    return (cs[-1]["kwh"] / cs[-2]["kwh"] - 1) * 100


# ---------- PREVISÃO ----------
# t de Student bicaudal para 80% de confiança, por graus de liberdade (n - 2)
_T80 = {1: 3.078, 2: 1.886, 3: 1.638, 4: 1.533, 5: 1.476, 6: 1.440, 7: 1.415,
        8: 1.397, 9: 1.383, 10: 1.372, 11: 1.363, 12: 1.356}


def _t80(gl):
    return _T80.get(gl, 1.310 if gl < 30 else 1.282)


def previsao(contas):
    """Projeção do próximo mês (kWh) com faixa de ~80% de confiança. Precisa de 3+ meses válidos.

    Método: regressão linear sobre o histórico. O ponto de partida é a média entre o último
    consumo real e o valor da reta no último mês (isso evita que um mês fora da curva puxe tudo).
    A TENDÊNCIA é AMORTECIDA quando há poucos meses (fator min(1, (n-1)/8): 25% com 3 meses,
    100% com 9 ou mais), porque a inclinação estimada com poucos pontos é instável. A faixa usa
    o intervalo de predição da regressão (t de Student, 80%) e nunca é menor que 3% do consumo
    recente. A previsão nunca é negativa.

    Retorna None com menos de 3 meses. Chaves antigas: p, lo, hi. Novas: n, conf, r2,
    tendencia (kWh/mês), amortecimento, pct_vs_ultimo, r (R$ estimado) e r_lo/r_hi, metodo.
    """
    cs = _validas(contas)
    n = len(cs)
    if n < MIN_MESES_PREVISAO:
        return None
    ys = [c["kwh"] for c in cs]
    mx, my = (n - 1) / 2, mean(ys)
    sxx = sum((x - mx) ** 2 for x in range(n))
    b = sum((x - mx) * (y - my) for x, y in enumerate(ys)) / sxx
    a = my - b * mx
    res = [y - (a + b * x) for x, y in enumerate(ys)]
    sse = sum(r * r for r in res)
    sst = sum((y - my) ** 2 for y in ys)
    r2 = 1 - sse / sst if sst > 0 else None
    s = (sse / (n - 2)) ** 0.5

    phi = min(1.0, (n - 1) / 8)
    nivel = 0.5 * ys[-1] + 0.5 * (a + b * (n - 1))
    p = max(0.0, nivel + phi * b)
    se = s * math.sqrt(1 + 1 / n + (n - mx) ** 2 / sxx)
    margem = max(_t80(n - 2) * se, PISO_FAIXA * mean(ys[-3:]))
    lo, hi = max(0.0, p - margem), p + margem

    largura = (hi - lo) / p if p > 0 else float("inf")
    if n < 4 or largura > 0.30:
        conf = "Baixa"
    elif n < 6 or largura > 0.15:
        conf = "Média"
    else:
        conf = "Alta"
    t = tarifa(contas, ultimos=3)
    return {
        "p": p, "lo": lo, "hi": hi,
        "n": n, "conf": conf, "r2": r2, "tendencia": b, "amortecimento": phi,
        "pct_vs_ultimo": (p / ys[-1] - 1) * 100,
        "r": p * t, "r_lo": lo * t, "r_hi": hi * t,
        "metodo": "regressão linear com ponto de partida no último mês e tendência amortecida",
    }


# ---------- OPORTUNIDADES (premissas explícitas, trocar por fontes Procel/Inmetro) ----------
PREM = {
    "led": {"red": 0.50, "custo_un": 25, "txt": "Trocar por LED (premissa: potência cai 50%; R$ 25 por lâmpada)"},
    "ac": {"red": 0.08, "custo_un": 0, "txt": "Limpar filtros e fazer manutenção (premissa: melhora de 8%)"},
    "refrig": {"red": 0.06, "custo_un": 0, "txt": "Revisar vedação e temperatura (premissa: melhora de 6%)"},
    "forno": {"red": 0.10, "custo_un": 0, "txt": "Pré-aquecer só quando necessário (premissa: 10% menos tempo ligado)"},
}
CONF = {"led": "Alta", "forno": "Média", "ac": "Baixa", "refrig": "Baixa"}


def oportunidades(equip, contas):
    """Ações de economia por equipamento, da MAIOR para a menor economia mensal.
    Ignora equipamentos sem consumo (0 horas) e lâmpadas que já parecem LED (<= 15 W)."""
    t = tarifa(contas)
    if t <= 0:
        return []
    linhas = []
    for e in equip:
        p = PREM.get(e.get("tipo"))
        k = kwh_eq(e)
        if not p or k <= 0:
            continue
        if e.get("tipo") == "led" and _n(e.get("w")) <= LED_JA_EFICIENTE_W:
            continue
        eco = k * p["red"] * t
        inv = p["custo_un"] * max(0.0, _n(e.get("q")))
        linhas.append((eco, {
            "Equipamento": _nome(e),
            "Ação sugerida": p["txt"],
            "Economia/mês (R$)": round(eco, 2),
            "Investimento (R$)": round(inv, 2),
            "Retorno (meses)": round(inv / eco, 1) if inv > 0 and eco > 0 else 0.0,
            "Confiança": CONF.get(e.get("tipo"), "Baixa"),
        }))
    linhas.sort(key=lambda x: -x[0])
    return [l for _, l in linhas]


def resumo_oportunidades(equip, contas):
    """Soma das ações sugeridas: economia/mês e /ano, investimento total e retorno (None se não se aplica)."""
    ops = oportunidades(equip, contas)
    eco = sum(o["Economia/mês (R$)"] for o in ops)
    inv = sum(o["Investimento (R$)"] for o in ops)
    return {"n": len(ops), "eco_mes": eco, "eco_ano": eco * 12, "investimento": inv,
            "retorno": round(inv / eco, 1) if inv > 0 and eco > 0 else None}


def ranking(equip, contas):
    """Ranking de consumo: do equipamento que mais gasta para o que menos gasta.
    Chaves: Posição, Equipamento, kWh/mês, % do total, Acumulado (%), R$/mês (à tarifa efetiva)."""
    T, t, acum, linhas = total_est(equip), tarifa(contas), 0.0, []
    for i, e in enumerate(sorted(equip, key=kwh_eq, reverse=True), 1):
        k = kwh_eq(e)
        pc = k / T * 100 if T > 0 else 0.0
        acum += pc
        linhas.append({"Posição": i, "Equipamento": _nome(e), "kWh/mês": round(k, 1),
                       "% do total": round(pc, 1), "Acumulado (%)": round(min(acum, 100.0), 1),
                       "R$/mês": round(k * t, 2)})
    return linhas


# ---------- DIAGNÓSTICO ----------
def conciliacao(equip, contas):
    """Compara o consumo estimado pelos equipamentos com a última conta real.
    nivel: 'proximo' | 'abaixo' (equipamentos explicam pouco) | 'acima' | 'sem_estimativa'. None sem contas."""
    cs = _validas(contas)
    if not cs:
        return None
    T, real = total_est(equip), cs[-1]["kwh"]
    dif = (T / real - 1) * 100
    if T <= 0:
        nivel = "sem_estimativa"
    elif dif < -LIM_CONCILIACAO:
        nivel = "abaixo"
    elif dif > LIM_CONCILIACAO:
        nivel = "acima"
    else:
        nivel = "proximo"
    return {"estimado": T, "real": real, "mes": cs[-1]["m"], "dif_pct": dif,
            "cobertura_pct": T / real * 100, "nivel": nivel}


def _al(titulo, texto, conf, info=False):
    return {"titulo": titulo, "texto": texto, "conf": conf, "info": info}


def alertas(equip, contas):
    """Lista de alertas. Nunca afirma desperdício com certeza: usa 'possível oportunidade'.
    Ordem: erros prováveis de cadastro primeiro (invalidam o resto), depois variação, conciliação,
    itens de maior peso, tarifa, previsão, aviso de poucos meses e iluminação."""
    A = []
    cs = _validas(contas)
    if not equip or not cs:
        return A
    T, real = total_est(equip), cs[-1]["kwh"]

    # 0) Erros prováveis de cadastro
    for e in equip:
        k = kwh_eq(e)
        if k > real:
            A.append(_al(f"'{_nome(e)}' sozinho estima {_K(k)}/mês, mais que a conta inteira ({_K(real)})",
                         "Isso não fecha: confira se a potência está em watts (1 kW = 1.000 W) e revise horas por dia, "
                         "dias por mês e quantidade.", "Alta"))
        if _n(e.get("h")) > 24 or _n(e.get("d")) > 31:
            A.append(_al(f"'{_nome(e)}' tem horas/dia acima de 24 ou dias/mês acima de 31",
                         "Esses valores são impossíveis. Corrija o cadastro para o cálculo ficar correto.", "Alta"))
    if T <= 0:
        A.append(_al("Nenhum consumo estimado: os equipamentos estão com 0 horas de uso",
                     "Informe as horas por dia de uso para eu estimar o consumo e comparar com a conta.", "Alta"))

    # 1) Variação mês a mês
    v = variacao(contas)
    if v is not None and abs(v) >= LIM_VARIACAO:
        A.append(_al(f"Consumo {'aumentou' if v > 0 else 'diminuiu'} {abs(v):.0f}% em relação ao mês anterior",
                     "Verifique mudança de horário, novos equipamentos ou falha em refrigeração e climatização. "
                     "Com contas mensais não é possível saber em que horário o consumo ocorreu.", "Média"))

    # 2) Estimado x conta real
    cc = conciliacao(equip, contas)
    if cc["nivel"] == "abaixo":
        A.append(_al(f"Os equipamentos cadastrados explicam só {cc['cobertura_pct']:.0f}% da conta",
                     "Pode haver equipamento não cadastrado ou uso maior que o informado. Revise o inventário.", "Média"))
    elif cc["nivel"] == "acima":
        extra = (" A diferença é muito grande: confira também a potência (W) e a quantidade de cada item."
                 if cc["dif_pct"] > 100 else "")
        A.append(_al(f"A estimativa dos equipamentos está {cc['dif_pct']:.0f}% acima da conta real",
                     "As horas de uso informadas podem estar altas, ou os aparelhos funcionam só parte do tempo "
                     "(ex.: compressores)." + extra, "Média"))
    elif cc["nivel"] == "proximo":
        A.append(_al("Inventário e conta real estão próximos",
                     "A diferença é menor que 15%, então as estimativas por equipamento tendem a ser mais confiáveis.",
                     "Alta", True))

    # 3) Itens de maior peso (do maior para o menor)
    if T > 0 and len(equip) > 1:
        for e in sorted(equip, key=kwh_eq, reverse=True):
            s = participacao(e, equip)
            if s >= LIM_PARTICIPACAO:
                A.append(_al(f"{_nome(e)} representa {s:.0f}% do consumo estimado",
                             "É o item de maior peso. Ajustes de uso ou eficiência aqui têm mais efeito.", "Média"))

    # 4) Tarifa efetiva subindo
    if len(cs) >= 4:
        tarifas = [c["v"] / c["kwh"] for c in cs]
        ant = mean(tarifas[-6:-1])
        if ant > 0 and (tarifas[-1] / ant - 1) * 100 >= LIM_TARIFA:
            A.append(_al(f"A tarifa efetiva subiu {(tarifas[-1] / ant - 1) * 100:.0f}% contra a média dos meses anteriores",
                         "A tarifa efetiva (total pago ÷ kWh) inclui impostos e bandeiras. Confira a bandeira tarifária "
                         "e cobranças extras na fatura.", "Média"))

    # 5) Previsão de alta
    p = previsao(contas)
    if p and p["pct_vs_ultimo"] >= LIM_PREVISAO:
        A.append(_al(f"A previsão indica alta de {p['pct_vs_ultimo']:.0f}% no próximo mês (cerca de {_K(p['p'])})",
                     "É uma projeção do histórico, não uma garantia. Vale acompanhar o consumo nas próximas semanas.",
                     p["conf"]))

    # 6) Poucos meses de conta
    if len(cs) < MIN_MESES_PREVISAO:
        A.append(_al(f"Poucos meses de conta cadastrados ({len(cs)})",
                     "Com menos de 3 meses não calculo previsão e as comparações têm menos confiança. "
                     "Cadastre de 4 a 6 contas.", "Alta"))

    # 7) Iluminação (só se ainda não parecer LED)
    leds = [e for e in equip if e.get("tipo") == "led" and kwh_eq(e) > 0 and _n(e.get("w")) > LED_JA_EFICIENTE_W]
    if leds:
        led = max(leds, key=kwh_eq)
        A.append(_al("Possível oportunidade: iluminação",
                     f"'{_nome(led)}' pode ser candidata à troca por LED. Confirme o tipo de lâmpada instalada.", "Alta"))
    return A


# ---------- SIMULADOR ----------
def simular(e, nova_w, novas_h, investimento, t, novos_dias=None, nova_q=None):
    """Compara o cenário atual do equipamento `e` com um cenário hipotético.

    Obrigatórios (como antes): nova potência por unidade (W), novas horas/dia, investimento (R$)
    e tarifa (R$/kWh). Opcionais: novos_dias (dias/mês) e nova_q (quantidade).
    Chaves antigas: k0, k1, dk, custo0, custo1, eco, ret (None = não se paga ou sem custo).
    Novas: pct (variação do consumo, None se o atual é 0), eco_ano, status
    ('economia' | 'aumento' | 'sem_mudanca') e avisos (lista de textos)."""
    avisos = []
    w1, h1, inv, t = _n(nova_w), _n(novas_h), _n(investimento), _n(t)
    if w1 < 0 or h1 < 0 or inv < 0 or t < 0:
        avisos.append("Valores negativos foram tratados como 0.")
    w1, h1, inv, t = max(0.0, w1), max(0.0, h1), max(0.0, inv), max(0.0, t)
    if h1 > 24:
        avisos.append("Horas por dia não podem passar de 24; usei 24.")
        h1 = 24.0
    d1 = _n(e.get("d")) if novos_dias is None else _n(novos_dias)
    q1 = _n(e.get("q")) if nova_q is None else _n(nova_q)
    d1, q1 = max(0.0, d1), max(0.0, q1)
    if d1 > 31:
        avisos.append("Dias por mês não podem passar de 31; usei 31.")
        d1 = 31.0

    k0 = kwh_eq(e)
    k1 = w1 * q1 * h1 * d1 / 1000
    dk = k0 - k1
    eco = dk * t
    ret = inv / eco if dk > 0 and inv > 0 and eco > 0 else None

    if k0 <= 0:
        avisos.append("O equipamento está com 0 horas de uso no cenário atual: não há consumo para reduzir.")
    if t <= 0:
        avisos.append("Sem tarifa (cadastre contas): os valores em R$ ficam zerados.")
    if inv > 0 and dk <= 0:
        avisos.append("Com estes valores o investimento não se paga, porque não há economia.")
    status = "economia" if dk > 1e-9 else ("aumento" if dk < -1e-9 else "sem_mudanca")
    return {"k0": k0, "k1": k1, "dk": dk, "custo0": k0 * t, "custo1": k1 * t, "eco": eco, "ret": ret,
            "pct": (-dk / k0 * 100) if k0 > 0 else None, "eco_ano": eco * 12,
            "status": status, "avisos": avisos}


# ---------- ASSISTENTE (perguntas prontas, respostas só com números calculados) ----------
def _r_maior(equip, contas):
    T, t = total_est(equip), tarifa(contas)
    if T <= 0:
        return "Todos os equipamentos estão com 0 horas de uso. Informe as horas por dia para eu estimar o consumo."
    r = ranking(equip, contas)[0]
    return (f"{r['Equipamento']} representa a maior parte: cerca de {_K(r['kWh/mês'])}/mês, "
            f"{_P(r['% do total'])} do consumo estimado ({_K(T)}), o que equivale a cerca de {_R(r['R$/mês'])}/mês "
            f"à tarifa efetiva de {_R(t)}/kWh. É uma estimativa por potência × tempo de uso.")


def _r_aumento(equip, contas):
    cs = _validas(contas)
    v = variacao(contas)
    if v is None:
        return "Preciso de pelo menos 2 meses de conta para comparar."
    base = f"O consumo variou {_P(v, 1, True)} contra o mês anterior ({_K(cs[-2]['kwh'])} → {_K(cs[-1]['kwh'])}). "
    if abs(v) < 5:
        return base + "A variação é pequena."
    if v < 0:
        return (base + "Pelos números, o consumo diminuiu, não aumentou. Se esperava um aumento, "
                "confira se a conta do mês anterior foi digitada corretamente.")
    txt = base + ("Não consigo afirmar a causa só com contas mensais. Verifique mudanças de horário, "
                  "novos equipamentos, refrigeração e climatização.")
    if len(cs) >= 3:
        altas = sum(1 for i in range(1, len(cs)) if cs[i]["kwh"] > cs[i - 1]["kwh"])
        txt += f" Nos {len(cs) - 1} meses comparáveis do histórico, o consumo subiu em {altas}."
    if total_est(equip) > 0:
        top = ranking(equip, contas)[:2]
        txt += " Os itens de maior peso para conferir primeiro são " + " e ".join(
            f"{r['Equipamento']} ({_P(r['% do total'])})" for r in top) + "."
    return txt


def _r_priorizar(equip, contas):
    ops = oportunidades(equip, contas)
    if not ops:
        return "Não encontrei ações para os tipos de equipamento cadastrados."
    linhas = [f"{k + 1}. {o['Equipamento']}: {o['Ação sugerida']}. Economia estimada de {_R(o['Economia/mês (R$)'])}/mês "
              f"(confiança {o['Confiança'].lower()})." for k, o in enumerate(ops[:3])]
    soma = sum(o["Economia/mês (R$)"] for o in ops[:3])
    return ("Pelas premissas atuais, eu começaria por:\n\n" + "\n\n".join(linhas)
            + f"\n\nJuntas, essas ações somam cerca de {_R(soma)}/mês.")


def _r_led(equip, contas):
    leds = [e for e in equip if e.get("tipo") == "led"]
    if not leds:
        return "Não há iluminação marcada como tipo 'led' no inventário."
    ops = [o for o in oportunidades(equip, contas) if o["Ação sugerida"].startswith("Trocar por LED")]
    if not ops:
        if all(kwh_eq(e) <= 0 for e in leds):
            return "A iluminação cadastrada está com 0 horas de uso, então não há consumo a reduzir."
        return (f"Pelos dados, a iluminação já parece LED (até {LED_JA_EFICIENTE_W:.0f} W por lâmpada), "
                "então a troca traria pouca economia.")
    eco = sum(o["Economia/mês (R$)"] for o in ops)
    inv = sum(o["Investimento (R$)"] for o in ops)
    ret = f"retorno em cerca de {_fmt(inv / eco, 1)} meses" if inv > 0 and eco > 0 else "sem custo informado"
    return (f"Pela premissa de redução de 50% da potência, a economia estimada é de {_R(eco)}/mês, "
            f"com investimento de {_R(inv)} ({ret}). Confirme o preço real das lâmpadas.")


def _r_maior_economia(equip, contas):
    ops = oportunidades(equip, contas)
    if not ops:
        return "Não encontrei ações para os tipos de equipamento cadastrados."
    o = ops[0]
    return (f"{o['Equipamento']}: {o['Ação sugerida']}. Economia estimada de {_R(o['Economia/mês (R$)'])}/mês "
            f"(tarifa efetiva de {_R(tarifa(contas))}/kWh, confiança {o['Confiança'].lower()}).")


def _r_proximo_mes(equip, contas):
    p = previsao(contas)
    if p is None:
        return (f"Preciso de pelo menos {MIN_MESES_PREVISAO} meses de conta para prever "
                f"(hoje há {len(_validas(contas))}).")
    return (f"A previsão é de cerca de {_K(p['p'])} no próximo mês (faixa de {_K(p['lo'])} a {_K(p['hi'])}), "
            f"ou seja, {_P(p['pct_vs_ultimo'], 1, True)} contra o último mês. Isso dá cerca de {_R(p['r'])} "
            f"(faixa de {_R(p['r_lo'])} a {_R(p['r_hi'])}) pela tarifa efetiva recente. Confiança {p['conf'].lower()}, "
            f"com {p['n']} meses de histórico. É uma projeção do passado, não uma garantia.")


def _r_explica(equip, contas):
    c = conciliacao(equip, contas)
    if c["nivel"] == "sem_estimativa":
        return "Os equipamentos estão com 0 horas de uso, então a estimativa é zero. Informe as horas por dia."
    num = f"{_K(c['estimado'])} estimados contra {_K(c['real'])} na conta"
    if c["nivel"] == "proximo":
        return (f"Sim, bem próximo: os equipamentos explicam cerca de {_P(c['cobertura_pct'])} da conta ({num}). "
                "A diferença é menor que 15%, então as estimativas por equipamento tendem a ser mais confiáveis.")
    if c["nivel"] == "abaixo":
        return (f"Só em parte: os equipamentos explicam cerca de {_P(c['cobertura_pct'])} da conta ({num}). "
                "Pode haver equipamento não cadastrado ou uso maior que o informado.")
    extra = " Como a diferença é muito grande, confira também potência (W) e quantidades." if c["dif_pct"] > 100 else ""
    return (f"A estimativa está {_P(c['dif_pct'])} acima da conta real ({num}). As horas informadas podem estar altas, "
            "ou os aparelhos funcionam só parte do tempo (ex.: compressores)." + extra)


def _r_todas(equip, contas):
    r = resumo_oportunidades(equip, contas)
    if r["n"] == 0:
        return "Não encontrei ações para os tipos de equipamento cadastrados."
    ret = (f" O investimento total seria de {_R(r['investimento'])}, com retorno em cerca de {_fmt(r['retorno'], 1)} meses."
           if r["retorno"] else " Não há investimento informado nessas ações.")
    return (f"Seguindo as {r['n']} ações sugeridas, a economia estimada é de cerca de {_R(r['eco_mes'])}/mês "
            f"({_R(r['eco_ano'])}/ano).{ret} São estimativas baseadas nas premissas descritas em cada ação.")


def _r_top3(equip, contas):
    if total_est(equip) <= 0:
        return "Todos os equipamentos estão com 0 horas de uso. Informe as horas por dia para eu montar o ranking."
    top = ranking(equip, contas)[:3]
    linhas = [f"{r['Posição']}. {r['Equipamento']}: {_K(r['kWh/mês'])}/mês, {_P(r['% do total'])} do total, "
              f"cerca de {_R(r['R$/mês'])}/mês." for r in top]
    return ("Os que mais gastam, pela estimativa de potência × tempo de uso:\n\n" + "\n\n".join(linhas)
            + f"\n\nJuntos, eles somam {_P(top[-1]['Acumulado (%)'])} do consumo estimado.")


_ASSISTENTE = [
    ("Qual equipamento representa a maior parte do meu consumo estimado?", _r_maior),
    ("Por que minha conta aumentou?", _r_aumento),
    ("Quais mudanças eu deveria priorizar?", _r_priorizar),
    ("Vale a pena trocar a iluminação por LED?", _r_led),
    ("Qual ação tem maior economia potencial?", _r_maior_economia),
    ("Quanto devo gastar no próximo mês?", _r_proximo_mes),
    ("Meus equipamentos explicam a minha conta de luz?", _r_explica),
    ("Quanto eu economizaria seguindo todas as sugestões?", _r_todas),
    ("Quais são os 3 equipamentos que mais gastam?", _r_top3),
]
PERGUNTAS = [q for q, _ in _ASSISTENTE]


def responder(pergunta, equip, contas):
    """Responde uma das PERGUNTAS usando só números calculados aqui. Nunca lança erro."""
    if not equip or not _validas(contas):
        return "Cadastre equipamentos e ao menos uma conta para eu poder responder."
    for q, f in _ASSISTENTE:
        if q == pergunta:
            return f(equip, contas)
    return "Escolha uma das perguntas da lista."