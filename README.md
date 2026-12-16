# Economiq: energia consciente

Plataforma de diagnóstico e otimização energética para pequenos comércios. O comerciante cadastra seus equipamentos e as contas de luz, e o Economiq mostra onde a energia está sendo usada, aponta oportunidades de economia, simula mudanças e projeta o consumo do próximo mês.

Projeto desenvolvido para o desafio **Prosperidade com IA: inovação para trabalho, energia e comunidades** (IFRN, Campus Parnamirim, 2026).
ODS relacionadas: 7, 8, 9, 10 e 11.

**Equipe:** Ana Flávia Lima de Sousa, Caio de Souza Damasceno e Emanuel Vitor Lucena dos Santos.

## O que ele faz

- **Equipamentos:** estima o consumo mensal de cada aparelho e mostra quanto cada um pesa no total.
- **Contas de energia:** registra o histórico em kWh e R$ e calcula a tarifa efetiva e a variação mês a mês.
- **Diagnóstico:** compara o consumo estimado com a conta real e emite alertas, sempre como "possível oportunidade" e nunca como certeza.
- **Ranking e plano de ação:** ordena as ações por economia estimada, com investimento, retorno e grau de confiança.
- **Simulador:** compara o cenário atual de um equipamento com um cenário hipotético (potência, horas, investimento).
- **Previsão:** projeta o consumo e o custo do próximo mês, com faixa de incerteza. Exige ao menos 3 meses de contas.
- **Assistente:** responde a perguntas prontas usando só números calculados pelo sistema. Opcionalmente, uma IA generativa reescreve a resposta em linguagem mais simples.

## Como rodar

Requer Python 3.12 ou mais novo.

```bash
pip install -r requirements.txt
streamlit run app.py
```

Com `runOnSave = true` (já configurado em `.streamlit/config.toml`), a página atualiza sozinha quando um arquivo é salvo. Se mudar o `motor.py` e a tela não atualizar, reinicie o Streamlit.

## IA generativa (opcional)

O assistente funciona sem IA. O botão **"Explicar com IA"** só fica ativo se houver uma chave configurada.

1. Crie uma chave de API do Google Gemini.
2. Guarde a chave **fora do código**, de uma destas formas:
   - arquivo `.streamlit/secrets.toml`:
     ```toml
     GEMINI_API_KEY = "sua-chave"
     ```
   - variável de ambiente `GEMINI_API_KEY`.
3. Reinicie o Streamlit.

O modelo padrão é `gemini-2.5-flash` e pode ser trocado com a variável de ambiente `ECONOMIQ_MODELO`.

**Como a IA é usada com segurança**

- A IA só reescreve. O cálculo é feito pelo `motor.py`.
- Ela recebe apenas a pergunta (de uma lista fixa) e a resposta já calculada. Nome do estabelecimento, contas e equipamentos cadastrados não são enviados.
- Depois da reescrita, todo número do texto é conferido contra os números da resposta calculada. Se houver número novo, o texto da IA é descartado.
- Se faltar chave ou internet, ou a API falhar, o app mostra a resposta calculada original.
- O recurso vem desligado e só é usado quando o usuário ativa.

> Nunca envie a chave para o GitHub. O `.gitignore` já protege `.streamlit/secrets.toml`.

## Estrutura

| Arquivo | Função |
|---|---|
| `app.py` | Interface em Streamlit |
| `motor.py` | Cálculos e regras, sem interface |
| `assistente_ia.py` | Reescrita opcional das respostas com IA, com conferência dos números |
| `dados.json` | Dados cadastrados. Criado ao editar, salvo localmente |
| `test_motor.py` | Testes do motor |
| `test_assistente_ia.py` | Testes da camada de IA (não chamam a API) |
| `validar_previsao.py` | Mede a qualidade da previsão em séries sintéticas |
| `.streamlit/config.toml` | Tema e configuração do servidor |
| `img/logo.png` | Logotipo |

## Como os cálculos funcionam

- **Consumo estimado por equipamento:** `potência (W) × quantidade × horas por dia × dias por mês ÷ 1000`. É uma estimativa por potência nominal: aparelhos como ar-condicionado e refrigeradores variam durante o funcionamento.
- **Tarifa efetiva:** total pago ÷ total de kWh das contas informadas. Inclui impostos e bandeiras. Por isso, o valor em reais das economias é uma estimativa.
- **Previsão:** regressão linear sobre o histórico, com tendência amortecida quando há poucos meses e faixa de ~80% de confiança. Nunca devolve valor negativo.
- **Alertas:** regras explícitas com limiares ajustáveis no topo do `motor.py` (variação mensal de 10%, diferença de 15% entre estimado e real, participação de 30% no consumo).
- **Oportunidades de economia:** usam premissas declaradas no `motor.py` (`PREM`): LED reduz 50% da potência, manutenção de ar-condicionado 8%, refrigeração 6% e forno 10%. São premissas da equipe, ainda sem validação em campo.

## Testes

```bash
python -m unittest -v test_motor
python -m unittest -v test_assistente_ia
python validar_previsao.py
```

Os testes não precisam de internet nem de chave de API.

## Limitações

- Os resultados dependem da qualidade dos dados informados e não são garantia de redução na conta.
- Com contas mensais, o sistema não consegue dizer em que horário um equipamento ficou ligado. Para isso seriam necessários dados mais detalhados, como medidores.
- A validação da previsão foi feita só com dados sintéticos. Falta testar com contas reais.
- A previsão não trata sazonalidade.
- O `dados.json` é local e de uso individual. No Streamlit Community Cloud ele não é permanente, então para a demonstração prefira rodar localmente.

## LGPD e privacidade

O app trabalha com dados que o próprio usuário informa (equipamentos e consumo), sem exigir dados pessoais. Evite digitar nome, CPF ou endereço nos campos. A reescrita por IA é opcional e envia apenas a pergunta e a resposta calculada.

## Declaração de uso de IA

Conforme as regras do desafio:

- **Durante o desenvolvimento:** ferramentas de IA generativa (Claude, da Anthropic) apoiaram a estruturação do código, a revisão lógica e a organização da documentação.
- **No produto:** o Google Gemini é usado, de forma opcional, para reescrever as respostas do assistente. Ele não realiza cálculos.

## Publicar (opcional)

Suba a pasta no GitHub e use o Streamlit Community Cloud com `app.py` como arquivo principal. Nas configurações do app, em *Secrets*, cadastre `GEMINI_API_KEY`.