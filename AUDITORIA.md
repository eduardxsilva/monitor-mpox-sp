# Auditoria técnica — Monitor Mpox SP (23/12/2026)

## Veredito
Programa bem estruturado para o tamanho: coleta separada da interface
(`scraper.py` × `app.py`), cache com TTL, dados reais sem simulação,
ausência de informação diferenciada de indisponibilidade, contraste
WCAG AA auditado, tema claro/escuro, testes de fumaca automatizados.

## Referências consultadas
- Streamlit Docs — Scaling and production deployment; Optimizing app performance
- OWASP Top 10 / ASVS — validação de entrada, codificação de saída (XSS),
  injeção de fórmula em CSV, segredos fora do código
- WCAG 2.2 AA e GOV.UK Design System — contraste 4,5:1, foco visível,
  alvos de toque ≥44px, status nunca só por cor
- Livros de referência da área: *Designing Data-Intensive Applications*
  (Kleppmann), *Web Application Security* (Hoffman), *Don't Make Me Think*
  (Krug), *Refactoring* (Fowler)

## Achados corrigidos nesta auditoria
1. XSS potencial no popup do mapa: dados da API entravam sem escape no
   HTML do Leaflet. Agora escapados no JavaScript.
2. Injeção de fórmula no CSV exportado: células começando com `= + - @`
   são neutralizadas (recomendação OWASP).
3. Validação de e-mail do alerta era fraca (`@` e ponto). Agora regex
   completa, limite de tamanho e teto de cadastros.
4. Leaflet via CDN sem verificação de integridade: adicionado SRI
   (integrity + crossorigin) no CSS e no JS.
5. Cache sem limite de entradas: `max_entries=4` além do TTL de 15 min.
6. `.gitignore` reforçado: `data/` (e-mails de alerta), `.venv`,
   `secrets.toml` fora do repositório.
7. Teste automatizado `test_app.py` cobrindo carga, indicador e limpar filtros.

## Riscos e limites conhecidos (não corrigidos, decisão de produto)
- Chave Pix pública no código: é intencional (chave de recebimento),
  mas o beneficiário precisa ser confirmado pelo mantenedor.
- Alertas por e-mail ainda só registram localmente; falta o disparador
  (cron + serviço de envio) e política de privacidade/LGPD para os e-mails.
- Classificação de disponibilidade é interpretação dos códigos da API,
  sem documentação oficial da Prefeitura.
- Sem domínio próprio nem cabeçalhos de segurança próprios: o Streamlit
  Cloud controla essa camada.
- Dependências com faixa ampla (`streamlit>=1.40,<2`): considerar travar
  versões exatas para reprodutibilidade.
