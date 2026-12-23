# Monitor Mpox — Município de São Paulo

Aplicação em Streamlit para consultar informações públicas de disponibilidade da vacina Mpox nas unidades de referência identificadas na API De Olho na Fila, da Prefeitura de São Paulo.

## Como funciona

- Consulta a API pública diretamente ao abrir a aplicação.
- Permite atualizar os dados pelo botão **Consultar em tempo real**.
- Exibe unidades com registro específico para a vacina `MPOX - 1ª DOSE - SERVIÇOS DE REFERÊNCIA`.
- Permite filtrar os resultados por disponibilidade e região.
- Não interpreta a ausência de um registro Mpox como indisponibilidade.

## Executar localmente

Requer Python 3.10 ou superior.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

## Fonte de dados

API pública De Olho na Fila — Prefeitura de São Paulo:

https://deolhonafila-api.smsprefeiturasp.com.br/api/dados

## Limitações

Os códigos de disponibilidade são interpretados provisoriamente pelo aplicativo. Os dados podem apresentar atrasos ou inconsistências e não garantem estoque, agendamento ou atendimento. Confirme diretamente com a unidade antes de se deslocar.

## Implantação

O projeto pode ser implantado no Streamlit Community Cloud usando `app.py` como arquivo principal e `requirements.txt` como lista de dependências.

## Publicar no Streamlit Community Cloud (sem Render)

1. Suba esta pasta para um repositório no GitHub (app.py, scraper.py, requirements.txt, README.md, .gitignore e .streamlit/config.toml na raiz).
2. Em share.streamlit.io, clique em "Create app" > "Deploy a public app from GitHub".
3. Selecione o repositório, branch main e arquivo principal app.py.
4. Clique em Deploy. Não precisa de Render, servidor próprio nem agendador: o app consulta a API da Prefeitura ao abrir e no botão "Consultar em tempo real".
