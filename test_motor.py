"""Testes do motor do Economiq.  Rodar na pasta do projeto:   python -m unittest -v test_motor
Só usa a biblioteca padrão (não precisa instalar nada)."""
import copy
import json
import math
import os
import random
import re
import tempfile
import unittest

import motor as m

EQ = m.EXEMPLO["equip"]
CT = m.EXEMPLO["contas"]


def contas(*kwhs, tarifa=1.0):
    return [{"m": f"M{i}", "kwh": k, "v": k * tarifa} for i, k in enumerate(kwhs)]


def eq(nome="X", w=100, q=1, h=1, d=30, tipo="outro"):
    return {"nome": nome, "w": w, "q": q, "h": h, "d": d, "tipo": tipo}


# palavras-lixo de formatação (palavra inteira: "informadas" não conta)
LIXO = re.compile(r"\b(nan|inf|None|Traceback)\b")


def finito(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


class ContratoComAInterface(unittest.TestCase):
    """O app.py depende destes nomes e chaves. Se algum teste daqui falhar, AVISE O TIME."""

    def test_funcoes_e_constantes_publicas(self):
        for nome in ("carregar", "salvar", "restaurar", "kwh_eq", "total_est", "tarifa", "variacao",
                     "previsao", "alertas", "oportunidades", "simular", "responder", "PERGUNTAS", "TIPOS", "EXEMPLO"):
            self.assertTrue(hasattr(m, nome), nome)

    def test_chaves_previsao(self):
        self.assertTrue({"p", "lo", "hi"} <= set(m.previsao(CT)))

    def test_chaves_alertas(self):
        for a in m.alertas(EQ, CT):
            self.assertEqual({"titulo", "texto", "conf", "info"}, set(a))
            self.assertIn(a["conf"], ("Alta", "Média", "Baixa"))

    def test_chaves_oportunidades(self):
        esperado = {"Equipamento", "Ação sugerida", "Economia/mês (R$)", "Investimento (R$)", "Retorno (meses)", "Confiança"}
        for o in m.oportunidades(EQ, CT):
            self.assertEqual(esperado, set(o))

    def test_chaves_simular(self):
        s = m.simular(EQ[0], 2000, 5, 100, 1.0)
        self.assertTrue({"k0", "k1", "dk", "custo0", "custo1", "eco", "ret"} <= set(s))

    def test_perguntas_originais_nas_primeiras_posicoes(self):
        self.assertEqual(
            ["Qual equipamento representa a maior parte do meu consumo estimado?", "Por que minha conta aumentou?",
             "Quais mudanças eu deveria priorizar?", "Vale a pena trocar a iluminação por LED?",
             "Qual ação tem maior economia potencial?"], m.PERGUNTAS[:5])

    def test_assinaturas_antigas_continuam_validas(self):
        m.simular(EQ[0], 2000, 5, 100, 1.0)          # 5 argumentos posicionais, como no app.py
        m.responder(m.PERGUNTAS[0], EQ, CT)
        m.tarifa(CT)


class Basicos(unittest.TestCase):
    def test_kwh_eq(self):
        self.assertAlmostEqual(m.kwh_eq(eq(w=1000, q=2, h=5, d=30)), 300.0)

    def test_exemplo_bate_com_valores_conhecidos(self):
        self.assertAlmostEqual(m.total_est(EQ), 1264.6, places=1)
        self.assertAlmostEqual(m.tarifa(CT), 0.97226, places=4)
        self.assertAlmostEqual(m.variacao(CT), 12.174, places=2)

    def test_valores_invalidos_viram_zero(self):
        for ruim in (None, "abc", float("nan"), float("inf"), -5):
            self.assertEqual(m.kwh_eq(eq(w=ruim)), 0.0, ruim)
        self.assertEqual(m.kwh_eq({}), 0.0)

    def test_tarifa_janela_recente(self):
        c = [{"m": "a", "kwh": 100, "v": 100}, {"m": "b", "kwh": 100, "v": 200}]
        self.assertAlmostEqual(m.tarifa(c), 1.5)
        self.assertAlmostEqual(m.tarifa(c, ultimos=1), 2.0)

    def test_tarifa_e_variacao_ignoram_contas_invalidas(self):
        c = [{"m": "a", "kwh": 0, "v": 10}, {"m": "b", "kwh": None, "v": 5}, {"m": "c", "kwh": 100, "v": 90}]
        self.assertAlmostEqual(m.tarifa(c), 0.9)
        self.assertIsNone(m.variacao(c))
        self.assertEqual(m.tarifa([]), 0.0)

    def test_participacao_sem_divisao_por_zero(self):
        zero = [eq(h=0), eq(h=0)]
        self.assertEqual(m.participacao(zero[0], zero), 0.0)
        self.assertAlmostEqual(sum(m.participacao(e, EQ) for e in EQ), 100.0)


class Previsao(unittest.TestCase):
    def test_um_e_dois_meses_nao_preveem(self):
        self.assertIsNone(m.previsao(contas(1000)))
        self.assertIsNone(m.previsao(contas(1000, 1100)))
        self.assertIsNone(m.previsao([]))

    def test_tres_meses_preve_com_confianca_baixa(self):
        p = m.previsao(contas(1000, 1050, 1100))
        self.assertIsNotNone(p)
        self.assertEqual(p["conf"], "Baixa")

    def test_serie_crescente_preve_acima_do_ultimo(self):
        p = m.previsao(contas(*range(1000, 1600, 100)))
        self.assertGreater(p["p"], 1500)

    def test_serie_constante_tem_faixa_minima_de_3_porcento(self):
        p = m.previsao(contas(500, 500, 500, 500))
        self.assertAlmostEqual(p["p"], 500.0, places=6)
        self.assertGreaterEqual(p["hi"] - p["lo"], 2 * 0.03 * 500 - 1e-9)

    def test_serie_em_queda_nunca_negativa_e_faixa_nao_colapsa(self):
        p = m.previsao(contas(300, 200, 100))
        self.assertGreaterEqual(p["p"], 0)
        self.assertGreaterEqual(p["lo"], 0)
        self.assertGreater(p["hi"], p["lo"])          # antes: lo = hi = 0

    def test_ordem_lo_p_hi(self):
        r = random.Random(1)
        for _ in range(300):
            n = r.randint(3, 14)
            p = m.previsao(contas(*[r.uniform(50, 5000) for _ in range(n)]))
            self.assertLessEqual(p["lo"], p["p"] + 1e-9)
            self.assertLessEqual(p["p"], p["hi"] + 1e-9)

    def test_conta_com_kwh_nulo_nao_quebra(self):
        c = [{"m": "a", "kwh": None, "v": 1}, {"m": "b", "kwh": 2, "v": 1}, {"m": "c", "kwh": 3, "v": 1}]
        self.assertIsNone(m.previsao(c))              # só 2 válidas
        self.assertIsNotNone(m.previsao(c + [{"m": "d", "kwh": 4, "v": 1}]))

    def test_custo_previsto(self):
        p = m.previsao(contas(1000, 1000, 1000, 1000, tarifa=2.0))
        self.assertAlmostEqual(p["r"], p["p"] * 2.0)

    def test_mais_historico_estreita_a_faixa(self):
        base = [1000, 1020, 990, 1010, 1005, 995, 1015, 1000, 1008, 992, 1012, 1003]
        lar = lambda n: (lambda p: (p["hi"] - p["lo"]) / p["p"])(m.previsao(contas(*base[:n])))
        self.assertLess(lar(12), lar(4))


class Diagnostico(unittest.TestCase):
    def titulos(self, equip, cts):
        return [a["titulo"] for a in m.alertas(equip, cts)]

    def test_exemplo_mantem_os_alertas_originais(self):
        t = self.titulos(EQ, CT)
        self.assertEqual(["Consumo aumentou 12% em relação ao mês anterior", "Inventário e conta real estão próximos",
                          "Forno elétrico representa 37% do consumo estimado", "Possível oportunidade: iluminação"], t)

    def test_um_mes_de_conta(self):
        t = self.titulos(EQ, CT[:1])
        self.assertTrue(any("Poucos meses" in x for x in t))
        self.assertFalse(any("Consumo aumentou" in x or "diminuiu" in x for x in t))   # sem variação com 1 mês
        self.assertIsNone(m.variacao(CT[:1]))
        self.assertIsNone(m.previsao(CT[:1]))

    def test_conta_bem_menor_que_o_estimado(self):
        t = self.titulos(EQ, contas(400, 410, 395))
        self.assertTrue(any("acima da conta real" in x for x in t))
        cc = m.conciliacao(EQ, contas(400, 410, 395))
        self.assertEqual(cc["nivel"], "acima")
        self.assertGreater(cc["dif_pct"], 100)

    def test_conta_bem_maior_que_o_estimado(self):
        cc = m.conciliacao(EQ, contas(3000, 3000, 3000))
        self.assertEqual(cc["nivel"], "abaixo")
        self.assertTrue(any("explicam só" in x for x in self.titulos(EQ, contas(3000, 3000, 3000))))

    def test_equipamento_maior_que_a_conta_inteira_e_erro_de_cadastro(self):
        forno = copy.deepcopy(EQ)
        forno[0]["w"] = 30000                          # o erro que está no dados.json atual
        t = self.titulos(forno, CT)
        self.assertIn("sozinho estima", t[0])           # vem em primeiro lugar

    def test_horas_ou_dias_impossiveis(self):
        t = self.titulos([eq(h=30, w=10)], contas(500, 500, 500))
        self.assertTrue(any("acima de 24" in x for x in t))

    def test_todos_com_zero_horas(self):
        zero = [dict(e, h=0) for e in EQ]
        t = self.titulos(zero, CT)
        self.assertTrue(any("Nenhum consumo estimado" in x for x in t))
        self.assertFalse(any("representa" in x for x in t))          # sem % de participação absurda

    def test_sem_dados_devolve_lista_vazia(self):
        self.assertEqual(m.alertas([], CT), [])
        self.assertEqual(m.alertas(EQ, []), [])
        self.assertEqual(m.alertas(EQ, [{"m": "x", "kwh": 0, "v": 0}]), [])

    def test_tarifa_subindo(self):
        c = [{"m": str(i), "kwh": 1000, "v": v} for i, v in enumerate([1000, 1000, 1000, 1000, 1200])]
        self.assertTrue(any("tarifa efetiva subiu" in x for x in self.titulos([eq(w=1000, h=1, d=1000 // 30)], c)))

    def test_lampada_ja_led_nao_gera_alerta_de_troca(self):
        led = [eq("Lâmpadas", w=9, q=20, h=10, d=30, tipo="led")]
        self.assertFalse(any("iluminação" in x for x in self.titulos(led, contas(100, 100, 100))))
        self.assertEqual(m.oportunidades(led, contas(100, 100, 100)), [])


class Ranking(unittest.TestCase):
    def test_ordem_e_soma(self):
        r = m.ranking(EQ, CT)
        kwhs = [x["kWh/mês"] for x in r]
        self.assertEqual(kwhs, sorted(kwhs, reverse=True))
        self.assertEqual([x["Posição"] for x in r], list(range(1, len(EQ) + 1)))
        self.assertAlmostEqual(r[-1]["Acumulado (%)"], 100.0, places=0)
        self.assertEqual(r[0]["Equipamento"], "Forno elétrico")

    def test_todos_zero(self):
        r = m.ranking([eq(h=0), eq(h=0)], CT)
        self.assertTrue(all(x["% do total"] == 0 for x in r))

    def test_lista_vazia(self):
        self.assertEqual(m.ranking([], CT), [])

    def test_oportunidades_ordenadas_por_economia(self):
        eco = [o["Economia/mês (R$)"] for o in m.oportunidades(EQ, CT)]
        self.assertEqual(eco, sorted(eco, reverse=True))

    def test_equipamento_com_zero_horas_nao_gera_oportunidade(self):
        e = copy.deepcopy(EQ)
        e[4]["h"] = 0                                   # lâmpadas paradas
        nomes = [o["Equipamento"] for o in m.oportunidades(e, CT)]
        self.assertNotIn("Lâmpadas fluorescentes", nomes)   # antes: sugeria gastar R$ 500 com retorno "0"

    def test_oportunidades_sem_tarifa(self):
        self.assertEqual(m.oportunidades(EQ, []), [])

    def test_resumo(self):
        r = m.resumo_oportunidades(EQ, CT)
        self.assertEqual(r["n"], 5)
        self.assertAlmostEqual(r["eco_ano"], r["eco_mes"] * 12)
        self.assertAlmostEqual(r["investimento"], 500.0)
        self.assertEqual(m.resumo_oportunidades([], CT)["retorno"], None)


class Simulador(unittest.TestCase):
    e = eq(w=3000, q=1, h=6, d=26)

    def test_economia_basica(self):
        s = m.simular(self.e, 2000, 6, 500, 1.0)
        self.assertAlmostEqual(s["dk"], 156.0)
        self.assertAlmostEqual(s["eco"], 156.0)
        self.assertAlmostEqual(s["ret"], 500 / 156)
        self.assertEqual(s["status"], "economia")
        self.assertAlmostEqual(s["pct"], -33.333, places=2)
        self.assertAlmostEqual(s["eco_ano"], 156 * 12)

    def test_sem_mudanca(self):
        s = m.simular(self.e, 3000, 6, 0, 1.0)
        self.assertEqual(s["status"], "sem_mudanca")
        self.assertIsNone(s["ret"])

    def test_piora_nao_se_paga(self):
        s = m.simular(self.e, 3000, 12, 500, 1.0)
        self.assertEqual(s["status"], "aumento")
        self.assertLess(s["eco"], 0)
        self.assertIsNone(s["ret"])
        self.assertTrue(any("não se paga" in a for a in s["avisos"]))

    def test_desligar_tudo(self):
        s = m.simular(self.e, 0, 0, 0, 1.0)
        self.assertEqual(s["k1"], 0)
        self.assertAlmostEqual(s["pct"], -100.0)

    def test_equipamento_com_zero_horas(self):
        s = m.simular(eq(w=3000, h=0), 1000, 5, 100, 1.0)
        self.assertEqual(s["k0"], 0)
        self.assertIsNone(s["pct"])                      # sem divisão por zero
        self.assertTrue(any("0 horas" in a for a in s["avisos"]))

    def test_tarifa_zero(self):
        s = m.simular(self.e, 2000, 6, 500, 0.0)
        self.assertEqual(s["eco"], 0)
        self.assertIsNone(s["ret"])
        self.assertTrue(any("Sem tarifa" in a for a in s["avisos"]))

    def test_entradas_invalidas(self):
        s = m.simular(self.e, -5, 30, -1, float("nan"))
        for k in ("k0", "k1", "dk", "custo0", "custo1", "eco", "eco_ano"):
            self.assertTrue(finito(s[k]), k)
        self.assertEqual(s["k1"], 0.0)                      # potência negativa virou 0
        self.assertTrue(s["avisos"])

    def test_parametros_opcionais(self):
        s = m.simular(self.e, 3000, 6, 0, 1.0, novos_dias=13)    # metade dos dias
        self.assertAlmostEqual(s["dk"], m.kwh_eq(self.e) / 2)
        s2 = m.simular(self.e, 3000, 6, 0, 1.0, nova_q=2)
        self.assertAlmostEqual(s2["dk"], -m.kwh_eq(self.e))


class Assistente(unittest.TestCase):
    CENARIOS = {
        "exemplo": (EQ, CT),
        "1 mês": (EQ, CT[:1]),
        "2 meses": (EQ, CT[:2]),
        "tudo 0 horas": ([dict(e, h=0) for e in EQ], CT),
        "conta menor que o estimado": (EQ, contas(400, 410, 395)),
        "só um equipamento": ([eq(w=100, h=2)], contas(100, 110, 120)),
        "sem led": ([e for e in EQ if e["tipo"] != "led"], CT),
        "led já eficiente": ([eq("Lâmp", w=9, q=20, h=10, tipo="led")], contas(100, 100, 100)),
        "led parado": ([eq("Lâmp", w=40, q=20, h=0, tipo="led")], contas(100, 100, 100)),
        "só tipo 'outro'": ([eq(tipo="outro")], contas(100, 100, 100)),
        "consumo caindo": (EQ, contas(1500, 1400, 1300, 1000)),
    }

    def test_nenhuma_pergunta_quebra_nem_devolve_lixo(self):
        for nome, (e, c) in self.CENARIOS.items():
            for q in m.PERGUNTAS:
                r = m.responder(q, e, c)
                self.assertIsInstance(r, str)
                self.assertTrue(r.strip(), (nome, q))
                self.assertIsNone(LIXO.search(r), (nome, q, r))

    def test_sem_dados(self):
        for q in m.PERGUNTAS:
            self.assertIn("Cadastre", m.responder(q, [], CT))
            self.assertIn("Cadastre", m.responder(q, EQ, []))

    def test_pergunta_desconhecida(self):
        self.assertIn("Escolha uma das perguntas", m.responder("qualquer coisa", EQ, CT))

    def test_respostas_com_numeros_calculados(self):
        r = m.responder(m.PERGUNTAS[0], EQ, CT)
        self.assertIn("Forno elétrico", r)
        self.assertIn("37%", r)
        r = m.responder("Quanto devo gastar no próximo mês?", EQ, CT)
        self.assertIn("faixa", r)
        self.assertIn("R$", r)

    def test_um_mes_pede_mais_dados(self):
        self.assertIn("pelo menos 2 meses", m.responder(m.PERGUNTAS[1], EQ, CT[:1]))
        self.assertIn("pelo menos 3 meses", m.responder("Quanto devo gastar no próximo mês?", EQ, CT[:2]))

    def test_pergunta_do_aumento_quando_o_consumo_caiu(self):
        r = m.responder(m.PERGUNTAS[1], EQ, contas(1500, 1400, 1300, 1000))
        self.assertIn("diminuiu", r)


class Arquivo(unittest.TestCase):
    def setUp(self):
        self.antigo = m.ARQ
        self.dir = tempfile.TemporaryDirectory()
        m.ARQ = os.path.join(self.dir.name, "dados.json")

    def tearDown(self):
        m.ARQ = self.antigo
        self.dir.cleanup()

    def test_sem_arquivo_usa_exemplo(self):
        self.assertEqual(m.carregar(), m.EXEMPLO)

    def test_json_quebrado_usa_exemplo(self):
        with open(m.ARQ, "w") as f:
            f.write("{isso nao e json")
        self.assertEqual(m.carregar(), m.EXEMPLO)

    def test_secao_faltando_e_completada(self):
        with open(m.ARQ, "w", encoding="utf-8") as f:
            json.dump({"equip": [], "estab": {"nome": "Minha loja"}}, f)
        d = m.carregar()
        self.assertEqual(d["equip"], [])                          # lista vazia do usuário é respeitada
        self.assertEqual(d["contas"], m.EXEMPLO["contas"])
        self.assertEqual(d["estab"]["nome"], "Minha loja")
        self.assertEqual(d["estab"]["tipo"], "Padaria")

    def test_salvar_e_carregar(self):
        d = copy.deepcopy(m.EXEMPLO)
        d["equip"][0]["w"] = 1234
        m.salvar(d)
        self.assertEqual(m.carregar()["equip"][0]["w"], 1234)
        self.assertFalse(os.path.exists(m.ARQ + ".tmp"))

    def test_restaurar(self):
        d = m.restaurar()
        self.assertEqual(d, m.EXEMPLO)
        self.assertEqual(m.carregar(), m.EXEMPLO)


class Robustez(unittest.TestCase):
    """Entradas aleatórias e malucas: nada pode quebrar nem produzir NaN/inf."""

    def test_fuzz(self):
        r = random.Random(2026)
        valores = [0, 0.0, 1, 5, 24, 31, 100, 1e6, -3, None, "x", float("nan"), float("inf"), 0.5]
        tipos = m.TIPOS + ["inexistente", None]
        for _ in range(3000):
            equip = [{"nome": r.choice(["A", "", None, "Forno"]), "w": r.choice(valores), "q": r.choice(valores),
                      "h": r.choice(valores), "d": r.choice(valores), "tipo": r.choice(tipos)}
                     for _ in range(r.randint(0, 5))]
            cts = [{"m": "x", "kwh": r.choice(valores), "v": r.choice(valores)} for _ in range(r.randint(0, 8))]
            m.total_est(equip), m.tarifa(cts), m.variacao(cts), m.previsao(cts), m.conciliacao(equip, cts)
            m.alertas(equip, cts), m.oportunidades(equip, cts), m.ranking(equip, cts), m.resumo_oportunidades(equip, cts)
            for q in m.PERGUNTAS + ["?"]:
                txt = m.responder(q, equip, cts)
                self.assertIsNone(LIXO.search(txt), txt)
            if equip:
                s = m.simular(equip[0], r.choice(valores), r.choice(valores), r.choice(valores), r.choice(valores))
                for k in ("k0", "k1", "dk", "custo0", "custo1", "eco", "eco_ano"):
                    self.assertTrue(finito(s[k]), (k, s))
            p = m.previsao(cts)
            if p:
                for k in ("p", "lo", "hi", "r", "r_lo", "r_hi"):
                    self.assertTrue(finito(p[k]), (k, p))
                self.assertLessEqual(p["lo"], p["p"] + 1e-9)


if __name__ == "__main__":
    unittest.main(verbosity=2)