"""Reproduz a validação da previsão (motor.previsao) com séries SINTÉTICAS.
Rodar:  python validar_previsao.py
Mede, para 3 a 12 meses de histórico: (1) erro médio ao prever o mês seguinte, comparado com a
regra ingênua "repete o último mês"; (2) quanto da faixa prometida (~80%) realmente cobre o valor real.
ATENÇÃO: são dados inventados (nível, tendência, ruído, sazonalidade suave e outliers). Serve para
comparar métodos entre si, não para garantir a precisão com contas reais."""
import math
import random
from statistics import mean

import motor as m

random.seed(2026)


def serie(n, gs):
    nivel = random.uniform(300, 3000)
    tend = random.gauss(0, gs) * nivel
    ruido = random.uniform(.01, .06) * nivel
    amp, fase = random.uniform(0, .08) * nivel, random.uniform(0, 2 * math.pi)
    s = [max(1, nivel + tend * t + amp * math.sin(2 * math.pi * t / 12 + fase) + random.gauss(0, ruido))
         for t in range(n + 1)]
    if random.random() < .2:                                   # 20% das séries têm um mês fora da curva
        s[random.randrange(0, n)] *= random.choice([.8, 1.2, 1.25, .75])
    return s


def contas(ys):
    return [{"m": str(i), "kwh": y, "v": y} for i, y in enumerate(ys)]


print(f"{'meses':6}{'erro motor':>12}{'erro "repete último"':>22}{'cobertura da faixa':>20}")
for n in (3, 4, 5, 6, 8, 12):
    err, ing, cob = [], [], []
    for _ in range(4000):
        s = serie(n, .015)
        hist, alvo = s[:n], s[n]
        p = m.previsao(contas(hist))
        err.append(abs(p["p"] - alvo) / alvo * 100)
        ing.append(abs(hist[-1] - alvo) / alvo * 100)
        cob.append(p["lo"] <= alvo <= p["hi"])
    print(f"{n:<6}{mean(err):>11.2f}%{mean(ing):>21.2f}%{mean(cob) * 100:>19.1f}%")