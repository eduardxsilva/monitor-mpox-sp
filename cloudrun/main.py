"""Monitor Mpox SP — versão sem Streamlit (FastAPI), pronta para Cloud Run.

Reaproveita o scraper.py original: consulta a API pública De Olho na Fila
da Prefeitura de São Paulo e exibe as unidades de referência de mpox.
Cache em memória de 10 minutos para não martelar a API a cada visita.
"""

import time
from threading import Lock

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

import scraper

app = FastAPI(title="Monitor Mpox SP")

CACHE_TTL_SEGUNDOS = 600
_cache = {"dados": None, "erro": None, "expira_em": 0.0}
_lock = Lock()


def obter_dados(forcar: bool = False) -> dict:
    agora = time.time()
    with _lock:
        if not forcar and _cache["dados"] is not None and agora < _cache["expira_em"]:
            return _cache["dados"]
        try:
            resultado = scraper.coletar()
            dados = scraper.gerar_dados_publicos(resultado)
            _cache["dados"] = dados
            _cache["erro"] = None
            _cache["expira_em"] = agora + CACHE_TTL_SEGUNDOS
            return dados
        except Exception as erro:  # API fora do ar, bloqueio, timeout etc.
            _cache["erro"] = f"{type(erro).__name__}: {erro}"
            if _cache["dados"] is not None:
                return _cache["dados"]  # serve o último dado bom
            raise


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/api/unidades")
def api_unidades(atualizar: bool = False):
    try:
        dados = obter_dados(forcar=atualizar)
        return JSONResponse(dados)
    except Exception as erro:
        return JSONResponse(
            {
                "erro": "Não foi possível consultar a API da Prefeitura agora.",
                "detalhe": f"{type(erro).__name__}: {erro}",
            },
            status_code=502,
        )


PAGINA = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Monitor Mpox — Município de São Paulo</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 0; background: #f6f4fb; color: #1c1a24; }
  header { background: #4b2e83; color: #fff; padding: 20px; }
  header h1 { margin: 0 0 4px; font-size: 1.4rem; }
  header p { margin: 0; opacity: .85; font-size: .9rem; }
  main { max-width: 960px; margin: 0 auto; padding: 16px; }
  .filtros { display: flex; gap: 8px; flex-wrap: wrap; margin: 12px 0; }
  button, select { padding: 8px 12px; border-radius: 8px; border: 1px solid #c9c2e0; background: #fff; cursor: pointer; }
  button.ativo { background: #4b2e83; color: #fff; }
  .card { background: #fff; border-radius: 12px; padding: 14px 16px; margin: 10px 0; box-shadow: 0 1px 3px rgba(0,0,0,.08); }
  .card h3 { margin: 0 0 4px; font-size: 1rem; }
  .meta { color: #555; font-size: .85rem; }
  .status { font-weight: 700; font-size: .8rem; padding: 2px 8px; border-radius: 999px; }
  .DISPONÍVEL { background: #d9f2e2; color: #116b35; }
  .INDISPONÍVEL { background: #fbe0e0; color: #8f1d1d; }
  .outro { background: #ece9f5; color: #4b2e83; }
  .aviso { background: #fff7e0; border: 1px solid #ecd27a; border-radius: 12px; padding: 12px 16px; font-size: .9rem; }
  #resumo { font-size: .95rem; margin: 8px 0; }
</style>
</head>
<body>
<header>
  <h1>💉 Monitor Mpox — Município de São Paulo</h1>
  <p>Unidades de referência e disponibilidade da vacina contra mpox, via API De Olho na Fila da Prefeitura.</p>
</header>
<main>
  <div class="aviso">Os códigos de disponibilidade são interpretados provisoriamente e os dados podem atrasar. Confirme com a unidade antes de se deslocar.</div>
  <div class="filtros">
    <select id="zona"><option value="">Todas as regiões</option></select>
    <button data-status="" class="ativo">Todas</button>
    <button data-status="DISPONÍVEL">Disponível</button>
    <button data-status="INDISPONÍVEL">Indisponível</button>
    <button id="atualizar">Consultar em tempo real</button>
  </div>
  <p id="resumo">Consultando a API da Prefeitura…</p>
  <div id="lista"></div>
</main>
<script>
let dados = null, statusFiltro = "";
const $ = id => document.getElementById(id);

function classeStatus(s){ return (s==="DISPONÍVEL"||s==="INDISPONÍVEL") ? s : "outro"; }

function render(){
  if(!dados) return;
  const zona = $("zona").value;
  const unidades = dados.unidades.filter(u =>
    (!zona || u.zona === zona) && (!statusFiltro || u.status_mpox === statusFiltro));
  $("resumo").textContent =
    `${dados.total_disponiveis} disponível(is) · ${dados.total_indisponiveis} indisponível(is) · ` +
    `${dados.total_nao_ofertadas} não ofertada(s) · ${dados.total_nao_localizadas} não localizada(s) — ` +
    `consulta de ${new Date(dados.fim_consulta).toLocaleString("pt-BR")}`;
  $("lista").innerHTML = unidades.map(u => `
    <div class="card">
      <h3>${u.unidade} <span class="status ${classeStatus(u.status_mpox)}">${u.status_mpox}</span></h3>
      <div class="meta">${u.zona}${u.distrito ? " · " + u.distrito : ""}${u.endereco ? "<br>" + u.endereco : ""}</div>
    </div>`).join("") || "<p>Nenhuma unidade nesse filtro.</p>";
}

async function carregar(atualizar){
  $("resumo").textContent = "Consultando a API da Prefeitura…";
  try {
    const r = await fetch("/api/unidades" + (atualizar ? "?atualizar=true" : ""));
    const j = await r.json();
    if(!r.ok) throw new Error(j.detalhe || j.erro || r.status);
    dados = j;
    const zonas = [...new Set(dados.unidades.map(u => u.zona))].sort();
    $("zona").innerHTML = '<option value="">Todas as regiões</option>' +
      zonas.map(z => `<option>${z}</option>`).join("");
    render();
  } catch(e) {
    $("resumo").textContent = "Não foi possível concluir a consulta à API da Prefeitura. " + e.message;
  }
}

document.querySelectorAll("button[data-status]").forEach(b => b.onclick = () => {
  document.querySelectorAll("button[data-status]").forEach(x => x.classList.remove("ativo"));
  b.classList.add("ativo"); statusFiltro = b.dataset.status; render();
});
$("zona").onchange = render;
$("atualizar").onclick = () => carregar(true);
carregar(false);
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def pagina():
    return PAGINA
