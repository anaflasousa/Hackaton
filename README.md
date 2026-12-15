# EcoPred (versão Python / Streamlit)

## Rodar
    pip install -r requirements.txt
    streamlit run app.py

## Arquivos
- motor.py : cálculos e regras. Sem interface.
- app.py   : telas (interface). Importa o motor.
- dados.json : criado sozinho ao editar dados (salvo localmente).
- .streamlit/config.toml : paleta de cores.

## Publicar (opcional)
Suba a pasta no GitHub e use o Streamlit Community Cloud (app.py como arquivo principal).
Lá o dados.json não é permanente; para o pitch, rode localmente.