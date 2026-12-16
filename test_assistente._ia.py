"""Testes da camada de IA (offline: usa um cliente falso, não chama a API).
Rodar:  python -m unittest -v test_assistente_ia
Se motor.py estiver na mesma pasta, os testes também usam as respostas reais do motor."""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import assistente_ia as ia

BASE = ("Forno elétrico representa a maior parte: cerca de 468 kWh/mês, 37% do consumo estimado "
        "(1.265 kWh), o que equivale a cerca de R$ 455,02/mês à tarifa efetiva de R$ 0,97/kWh. "
        "É uma estimativa por potência × tempo de uso.")
PERG = "Qual equipamento representa a maior parte do meu consumo estimado?"


def cliente_falso(texto=None, erro=None, stop="end_turn"):
    def criar(**kw):
        if erro:
            raise erro
        return NS(content=[NS(type="text", text=texto)], stop_reason=stop)
    return NS(messages=NS(create=criar))


class Numeros(unittest.TestCase):
    def valores(self, s):
        return [v for _, v, _ in ia.numeros(s)]

    def test_formato_brasileiro(self):
        self.assertEqual(self.valores("1.264,6 kWh e R$ 765,00 e 37% e 1.040"), [1264.6, 765.0, 37.0, 1040.0])

    def test_arredondar_pode_inventar_nao(self):
        self.assertEqual(ia.numeros_novos(BASE, "cerca de 468 kWh, 37%, R$ 455 e R$ 0,97"), [])
        self.assertEqual(ia.numeros_novos(BASE, "são 1.265 kWh"), [])

    def test_numero_inventado_e_detectado(self):
        self.assertEqual(ia.numeros_novos(BASE, "você economiza R$ 120 por mês"), ["120"])
        self.assertEqual(ia.numeros_novos(BASE, "37% e 52%"), ["52"])

    def test_inteiros_pequenos_sao_livres(self):
        self.assertEqual(ia.numeros_novos(BASE, "1. primeiro 2. segundo"), [])

    def test_token_malformado_conta_como_novo(self):
        self.assertEqual(ia.numeros_novos(BASE, "valores 1,2,3"), ["1,2,3"])


class Reescrever(unittest.TestCase):
    def test_aceita_texto_com_numeros_da_base(self):
        t = "O forno é o que mais pesa: cerca de 468 kWh por mês, 37% do total estimado."
        r = ia.reescrever(PERG, BASE, cliente_falso(t))
        self.assertEqual((r["origem"], r["texto"]), ("ia", t))

    def test_rejeita_numero_inventado(self):
        r = ia.reescrever(PERG, BASE, cliente_falso("O forno gasta 468 kWh e você pode economizar R$ 300."))
        self.assertEqual(r["origem"], "regras")
        self.assertEqual(r["texto"], BASE)
        self.assertIn("300", r["motivo"])

    def test_erro_da_api_vira_resposta_calculada(self):
        r = ia.reescrever(PERG, BASE, cliente_falso(erro=TimeoutError()))
        self.assertEqual((r["origem"], r["texto"]), ("regras", BASE))
        self.assertIn("TimeoutError", r["motivo"])

    def test_texto_vazio_ou_cortado(self):
        self.assertEqual(ia.reescrever(PERG, BASE, cliente_falso("  "))["origem"], "regras")
        self.assertEqual(ia.reescrever(PERG, BASE, cliente_falso("O forno 468", stop="max_tokens"))["origem"], "regras")

    def test_texto_longo_demais(self):
        self.assertEqual(ia.reescrever(PERG, BASE, cliente_falso("forno " * 400))["origem"], "regras")

    def test_sem_chave_nao_chama_a_api(self):
        with mock.patch.object(ia, "_chave", return_value=None):
            r = ia.reescrever(PERG, BASE)
        self.assertEqual(r["origem"], "regras")
        self.assertIn("chave", r["motivo"])

    def test_base_vazia(self):
        self.assertEqual(ia.reescrever(PERG, "", cliente_falso("x"))["origem"], "regras")

    def test_so_pergunta_e_resposta_vao_para_a_api(self):
        visto = {}

        def criar(**kw):
            visto.update(kw)
            return NS(content=[NS(type="text", text="O forno gasta 468 kWh.")], stop_reason="end_turn")
        ia.reescrever(PERG, BASE, NS(messages=NS(create=criar)))
        conteudo = visto["messages"][0]["content"]
        self.assertIn(PERG, conteudo)
        self.assertIn(BASE, conteudo)
        self.assertEqual(len(visto["messages"]), 1)


class ComOMotorReal(unittest.TestCase):
    """Se motor.py estiver presente: um texto que só repete os números do motor sempre passa,
    e um número a mais sempre é barrado, para todas as perguntas."""

    def test_todas_as_perguntas(self):
        try:
            import motor
        except ImportError:
            self.skipTest("motor.py não está na pasta")
        for q in motor.PERGUNTAS:
            base = motor.responder(q, motor.EXEMPLO["equip"], motor.EXEMPLO["contas"])
            self.assertEqual(ia.numeros_novos(base, base), [], q)
            r = ia.reescrever(q, base, cliente_falso(base + " Isso dá R$ 98765 por ano."))
            self.assertEqual(r["origem"], "regras", q)


if __name__ == "__main__":
    unittest.main(verbosity=2)