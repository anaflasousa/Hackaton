"""Motor de cálculo do EcoPred (sem interface).
Tudo aqui é cálculo e regras explícitas, sem IA inventando números.
A Pessoa 1 pode melhorar este arquivo sem mexer no app.py.
"""
import json
import os
from statistics import mean

ARQ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados.json")
TIPOS = ["outro", "led", "ac", "refrig", "forno"]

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


def carregar():
    """Lê dados.json (salvos localmente). Se não existir, usa o exemplo."""
    try:
        with open(ARQ, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return json.loads(json.dumps(EXEMPLO))


def salvar(dados):
    try:
        with open(ARQ, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def restaurar():
    d = json.loads(json.dumps(EXEMPLO))
    salvar(d)
    return d


# ---------- CÁLCULOS BÁSICOS ----------
def kwh_eq(e):
    """Consumo mensal estimado = W × qtd × horas/dia × dias/mês ÷ 1000."""
    return e["w"] * e["q"] * e["h"] * e["d"] / 1000


def total_est(equip):
    return sum(kwh_eq(e) for e in equip)


def tarifa(contas):
    """Tarifa efetiva média = total pago ÷ total de kWh."""
    k = sum(c["kwh"] for c in contas)
    return sum(c["v"] for c in contas) / k if k else 0.0


def variacao(contas):
    """Variação percentual do último mês contra o anterior (ou None)."""
    if len(contas) < 2 or not contas[-2]["kwh"]:
        return None
    return (contas[-1]["kwh"] / contas[-2]["kwh"] - 1) * 100


def previsao(contas):
    """Projeção linear do próximo mês com faixa de incerteza (precisa de 3+ meses)."""
    n = len(contas)
    if n < 3:
        return None
    xs = list(range(n))
    ys = [c["kwh"] for c in contas]
    mx, my = mean(xs), mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    a = my - b * mx
    sd = (sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys)) / max(1, n - 2)) ** 0.5
    p = a + b * n
    margem = max(1.5 * sd, p * 0.03)
    return {"p": p, "lo": p - margem, "hi": p + margem}


# ---------- OPORTUNIDADES (premissas explícitas, trocar por fontes Procel/Inmetro) ----------
PREM = {
    "led": {"red": 0.50, "custo_un": 25, "txt": "Trocar por LED (premissa: potência cai 50%; R$ 25 por lâmpada)"},
    "ac": {"red": 0.08, "custo_un": 0, "txt": "Limpar filtros e fazer manutenção (premissa: melhora de 8%)"},
    "refrig": {"red": 0.06, "custo_un": 0, "txt": "Revisar vedação e temperatura (premissa: melhora de 6%)"},
    "forno": {"red": 0.10, "custo_un": 0, "txt": "Pré-aquecer só quando necessário (premissa: 10% menos tempo ligado)"},
}
CONF = {"led": "Alta", "forno": "Média", "ac": "Baixa", "refrig": "Baixa"}


def oportunidades(equip, contas):
    t = tarifa(contas)
    r = []
    for e in equip:
        p = PREM.get(e.get("tipo"))
        if not p:
            continue
        eco = kwh_eq(e) * p["red"] * t
        inv = p["custo_un"] * e["q"]
        r.append({
            "Equipamento": e["nome"],
            "Ação sugerida": p["txt"],
            "Economia/mês (R$)": round(eco, 2),
            "Investimento (R$)": round(inv, 2),
            "Retorno (meses)": round(inv / eco, 1) if inv > 0 and eco > 0 else 0.0,
            "Confiança": CONF.get(e["tipo"], "Baixa"),
        })
    return r


# ---------- DIAGNÓSTICO ----------
def alertas(equip, contas):
    """Lista de alertas. Nunca afirma desperdício com certeza: usa 'possível oportunidade'."""
    A = []
    if not equip or not contas or not contas[-1]["kwh"]:
        return A
    T, c = total_est(equip), contas[-1]
    v = variacao(contas)
    if v is not None and abs(v) >= 10:
        A.append({"titulo": f"Consumo {'aumentou' if v > 0 else 'diminuiu'} {abs(v):.0f}% em relação ao mês anterior",
                  "texto": "Verifique mudança de horário, novos equipamentos ou falha em refrigeração e climatização. "
                           "Com contas mensais não é possível saber em que horário o consumo ocorreu.",
                  "conf": "Média", "info": False})
    df = (T / c["kwh"] - 1) * 100
    if df < -15:
        A.append({"titulo": f"Os equipamentos cadastrados explicam só {T / c['kwh'] * 100:.0f}% da conta",
                  "texto": "Pode haver equipamento não cadastrado ou uso maior que o informado. Revise o inventário.",
                  "conf": "Média", "info": False})
    elif df > 15:
        A.append({"titulo": f"A estimativa dos equipamentos está {df:.0f}% acima da conta real",
                  "texto": "As horas de uso informadas podem estar altas, ou os aparelhos funcionam só parte do tempo (ex.: compressores).",
                  "conf": "Média", "info": False})
    else:
        A.append({"titulo": "Inventário e conta real estão próximos",
                  "texto": "A diferença é menor que 15%, então as estimativas por equipamento tendem a ser mais confiáveis.",
                  "conf": "Alta", "info": True})
    for e in equip:
        s = kwh_eq(e) / T * 100 if T else 0
        if s >= 30:
            A.append({"titulo": f"{e['nome']} representa {s:.0f}% do consumo estimado",
                      "texto": "É o item de maior peso. Ajustes de uso ou eficiência aqui têm mais efeito.",
                      "conf": "Média", "info": False})
    led = next((e for e in equip if e.get("tipo") == "led"), None)
    if led:
        A.append({"titulo": "Possível oportunidade: iluminação",
                  "texto": f"'{led['nome']}' pode ser candidata à troca por LED. Confirme o tipo de lâmpada instalada.",
                  "conf": "Alta", "info": False})
    return A


# ---------- SIMULADOR ----------
def simular(e, nova_w, novas_h, investimento, t):
    k0 = kwh_eq(e)
    k1 = nova_w * e["q"] * novas_h * e["d"] / 1000
    dk = k0 - k1
    eco = dk * t
    ret = investimento / eco if dk > 0 and investimento > 0 and eco > 0 else None
    return {"k0": k0, "k1": k1, "dk": dk, "custo0": k0 * t, "custo1": k1 * t, "eco": eco, "ret": ret}


# ---------- ASSISTENTE (perguntas prontas, respostas só com números calculados) ----------
PERGUNTAS = [
    "Qual equipamento representa a maior parte do meu consumo estimado?",
    "Por que minha conta aumentou?",
    "Quais mudanças eu deveria priorizar?",
    "Vale a pena trocar a iluminação por LED?",
    "Qual ação tem maior economia potencial?",
]


def responder(pergunta, equip, contas):
    if not equip or not contas:
        return "Cadastre equipamentos e ao menos uma conta para eu poder responder."
    T, t = total_est(equip), tarifa(contas)
    ops = sorted(oportunidades(equip, contas), key=lambda x: -x["Economia/mês (R$)"])
    i = PERGUNTAS.index(pergunta) if pergunta in PERGUNTAS else -1
    if i == 0:
        e = max(equip, key=kwh_eq)
        return (f"{e['nome']} representa a maior parte: cerca de {kwh_eq(e):.0f} kWh/mês, "
                f"{kwh_eq(e) / T * 100:.0f}% do consumo estimado ({T:.0f} kWh). É uma estimativa por potência × tempo de uso.")
    if i == 1:
        v = variacao(contas)
        if v is None:
            return "Preciso de pelo menos 2 meses de conta para comparar."
        base = f"O consumo variou {v:+.1f}% contra o mês anterior ({contas[-2]['kwh']} → {contas[-1]['kwh']} kWh). "
        return base + ("Não consigo afirmar a causa só com contas mensais. Verifique mudanças de horário, novos equipamentos, "
                       "refrigeração e climatização." if abs(v) >= 5 else "A variação é pequena.")
    if i == 2:
        if not ops:
            return "Não encontrei ações para os tipos de equipamento cadastrados."
        linhas = [f"{k+1}. {o['Equipamento']}: {o['Ação sugerida']}. Economia estimada de R$ {o['Economia/mês (R$)']:.2f}/mês "
                  f"(confiança {o['Confiança'].lower()})." for k, o in enumerate(ops[:3])]
        return "Pelas premissas atuais, eu começaria por:\n\n" + "\n\n".join(linhas)
    if i == 3:
        led = [o for o in ops if o["Ação sugerida"].startswith("Trocar por LED")]
        if not led:
            return "Não há iluminação marcada como tipo 'led' no inventário."
        o = led[0]
        ret = f"retorno em cerca de {o['Retorno (meses)']:.1f} meses" if o["Retorno (meses)"] else "sem custo informado"
        return (f"Pela premissa de redução de 50% da potência, a economia estimada é de R$ {o['Economia/mês (R$)']:.2f}/mês, "
                f"com investimento de R$ {o['Investimento (R$)']:.2f} ({ret}). Confirme o preço real das lâmpadas.")
    if i == 4:
        if not ops:
            return "Não encontrei ações para os tipos de equipamento cadastrados."
        o = ops[0]
        return (f"{o['Equipamento']}: {o['Ação sugerida']}. Economia estimada de R$ {o['Economia/mês (R$)']:.2f}/mês "
                f"(tarifa efetiva de R$ {t:.2f}/kWh, confiança {o['Confiança'].lower()}).")
    return "Escolha uma das perguntas da lista."