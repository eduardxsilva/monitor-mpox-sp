# Monitor Mpox SP — sem Streamlit (Cloud Run)

Versão em FastAPI do Monitor Mpox, reaproveitando o `scraper.py` original.
Consulta a API pública De Olho na Fila da Prefeitura de São Paulo, com
cache de 10 minutos. Roda em contêiner: Google Cloud Run, Oracle Cloud
ou qualquer host Docker.

## Rodar local

```bash
pip install -r requirements.txt
uvicorn main:app --port 8080
```

## Publicar no Google Cloud Run (São Paulo)

```bash
gcloud run deploy monitor-mpox-sp \
  --source . \
  --region southamerica-east1 \
  --allow-unauthenticated \
  --max-instances 1 \
  --memory 512Mi
```

Defina também um alerta de orçamento no billing para travar qualquer custo.
