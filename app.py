"""Monitor Mpox SP — plataforma de monitoramento da vacina Mpox.

Arquitetura de coleta preservada: scraper.coletar() consulta a API
De Olho na Fila da Prefeitura (via proxy Cloudflare com cache quando
fora do Brasil) e devolve as 21 unidades de referência classificadas.
"""
from __future__ import annotations

import csv
import html
import io
import json
import re
import unicodedata

import requests
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo

import streamlit as st
import streamlit.components.v1 as components

from scraper import coletar

FUSO = ZoneInfo("America/Sao_Paulo")
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CHAVE_PIX = "71a2e72d-a224-485d-81bf-2f6684528eb3"
URL_OFICIAL = "https://deolhonafila.prefeitura.sp.gov.br/"
URL_SITE = "https://monitor-mpox-sp.streamlit.app/"

STATUS = [
    "DISPONÍVEL",
    "INDISPONÍVEL",
    "NÃO OFERTADA",
    "SEM INFORMAÇÃO",
    "NÃO LOCALIZADA NA API",
]

CORES = {
    "DISPONÍVEL": "#0A7D42",
    "INDISPONÍVEL": "#C81E1E",
    "NÃO OFERTADA": "#B7791F",
    "SEM INFORMAÇÃO": "#65676B",
    "NÃO LOCALIZADA NA API": "#65676B",
}

# Coordenadas reais, geocodificadas a partir dos endereços oficiais
# das unidades (API De Olho na Fila / cadastro municipal).
COORDENADAS = {
    "CIDADE LIDER": (-23.55404, -46.47108),
    "FIDELIS RIBEIRO": (-23.51186, -46.50542),
    "SAO MATEUS": (-23.59062, -46.48969),
    "NOSSA SENHORA DO O": (-23.49023, -46.69469),
    "SANTANA": (-23.48672, -46.62922),
    "CAMPOS ELISEOS": (-23.53188, -46.64192),
    "LAPA": (-23.52540, -46.70684),
    "BUTANTA": (-23.57274, -46.76113),
    "EMILIO RIBAS": (-23.55579, -46.66740),
    "HOSPITAL DAS CLINICAS": (-23.55662, -46.67021),
    "MITSUTANI": (-23.63272, -46.77566),
    "CIDADE DUTRA": (-23.71005, -46.70453),
    "M BOI MIRIM": (-23.66929, -46.75649),
    "SANTO AMARO": (-23.64946, -46.70296),
    "IPIRANGA": (-23.59696, -46.59982),
    "PENHA": (-23.52736, -46.55071),
    "HERBERT DE SOUZA": (-23.61007, -46.50138),
    "VILA PRUDENTE": (-23.58347, -46.58234),
    "JABAQUARA": (-23.64797, -46.63829),
    "CRT": (-23.59688, -46.63557),
    "UNIFESP": (-23.59826, -46.64282),
}

st.set_page_config(
    page_title="Monitor Mpox SP",
    page_icon="💉",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------- CSS
st.markdown(
    """
    <style>
    :root{
      --azul:#0B4F9C; --azul-escuro:#083A73; --azul-claro:#EAF2FA;
      --verde:#0A7D42; --vermelho:#C81E1E; --ambar:#8A5A00;
      --texto:#1A1A1A; --muted:#595959; --borda:#D9DEE5;
      --fundo:#F7F9FB; --superficie:#FFFFFF;
      --sombra:0 1px 2px rgba(16,42,80,.06),0 4px 16px rgba(16,42,80,.05);
    }
    .stApp{background:var(--fundo)}
    html{scroll-behavior:smooth}
    html,body,[class*="css"]{
      font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,
      Helvetica,Arial,sans-serif;color:var(--texto)}
    .block-container{max-width:1200px;padding-top:1.6rem;padding-bottom:3rem}
    h1,h2,h3{color:var(--texto)!important;letter-spacing:-.02em!important}
    .cabecalho{background:var(--superficie);border:1px solid var(--borda);
      border-top:4px solid var(--azul);border-radius:16px;
      padding:24px 28px;box-shadow:var(--sombra);margin-bottom:20px}
    .cabecalho h1{font-size:clamp(1.7rem,3vw,2.3rem);font-weight:800;
      margin:0 0 6px}
    .cabecalho .sub{color:var(--muted);font-size:1rem;line-height:1.55;
      max-width:68ch}
    .cabecalho .atualizacao{margin-top:14px;font-size:.9rem;color:var(--muted)}
    .cabecalho .atualizacao strong{color:var(--texto)}
    .ponto{display:inline-block;width:9px;height:9px;border-radius:50%;
      background:var(--verde);margin-right:7px;vertical-align:1px}
    .ponto.velho{background:#E0A800}
    div[data-testid="stButton"]>button{border-radius:999px;min-height:44px;
      font-weight:700;border:1px solid var(--borda);background:#fff;
      color:var(--texto);transition:all .15s ease}
    div[data-testid="stButton"]>button:hover{border-color:var(--azul);
      color:var(--azul);transform:translateY(-1px)}
    div[data-testid="stButton"]>button[kind="primary"]{
      background:var(--azul);color:#fff;border:none}
    div[data-testid="stButton"]>button[kind="primary"]:hover{
      background:var(--azul-escuro);color:#fff}
    .indicador{background:var(--superficie);border:1px solid var(--borda);
      border-radius:16px;padding:18px;box-shadow:var(--sombra);
      text-align:left}
    .indicador .num{font-size:2rem;font-weight:800;line-height:1.1;
      font-variant-numeric:tabular-nums}
    .indicador .rotulo{color:var(--muted);font-size:.86rem;font-weight:600;
      margin-top:4px;line-height:1.4}
    .unidade{background:var(--superficie);border:1px solid var(--borda);
      border-radius:16px;padding:20px;margin-bottom:14px;
      box-shadow:var(--sombra)}
    .unidade .nome{font-size:1.05rem;font-weight:800;line-height:1.4}
    .badge{display:inline-block;border-radius:999px;padding:4px 12px;
      font-size:.7rem;font-weight:800;letter-spacing:.04em;margin:8px 0}
    .badge.ok{background:#E6F4EA;color:var(--verde)}
    .badge.nao{background:#FDECEC;color:var(--vermelho)}
    .badge.amb{background:#FFF4D6;color:var(--ambar)}
    .badge.neu{background:#EFF1F4;color:#595959}
    .meta{color:var(--muted);font-size:.9rem;line-height:1.65}
    .meta strong{color:var(--texto)}
    .secao{font-size:.76rem;font-weight:800;letter-spacing:.1em;
      text-transform:uppercase;color:var(--azul);margin:26px 0 12px}
    .rodape{margin-top:40px;border-top:1px solid var(--borda);
      padding-top:22px;color:var(--muted);font-size:.86rem;line-height:1.7;
      text-align:center}
    a{color:var(--azul)}
    @media (prefers-reduced-motion:reduce){
      *{transition:none!important;animation:none!important}}
    @media print{
      header[data-testid="stHeader"],div[data-testid="stButton"],
      div[data-testid="stTextInput"],div[data-testid="stSelectbox"],
      iframe{display:none!important}
      .stApp{background:#fff}
      .unidade,.cabecalho,.indicador{box-shadow:none;break-inside:avoid}
    }
    </style>
    """,
    unsafe_allow_html=True,
)

try:
    _tema = st.context.theme.type
except Exception:
    _tema = "light"

if _tema == "dark":
    st.markdown(
        """
        <style>
        :root{--azul:#5AA2FF;--azul-escuro:#2D88FF;--azul-claro:#1C2B45;
          --verde:#4CC38A;--vermelho:#FF7A72;--ambar:#F5C451;
          --texto:#E4E6EB;--muted:#B0B3B8;--borda:#3E4042;
          --fundo:#18191A;--superficie:#242526;
          --sombra:0 1px 2px rgba(0,0,0,.4),0 4px 16px rgba(0,0,0,.3)}
        div[data-testid="stButton"]>button{background:#242526}
        .badge.ok{background:#14301F}.badge.nao{background:#3A1D1D}
        .badge.amb{background:#33290E}.badge.neu{background:#3A3B3C;color:#B0B3B8}
        @media print{.stApp{background:#fff}}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------ utilidades
def normalizar(valor) -> str:
    texto = unicodedata.normalize("NFKD", str(valor or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.upper().split())


def esc(valor, padrao="Não informado") -> str:
    texto = padrao if valor is None or str(valor).strip() == "" else str(valor)
    return html.escape(texto, quote=True)


def classe_badge(status: str) -> str:
    return {
        "DISPONÍVEL": "ok",
        "INDISPONÍVEL": "nao",
        "NÃO OFERTADA": "amb",
    }.get(status, "neu")


def coordenada(unidade: dict):
    nome = normalizar(unidade.get("unidade"))
    return next((v for k, v in COORDENADAS.items() if k in nome), None)


def url_mapa(unidade: dict) -> str:
    busca = quote_plus(
        f"{unidade.get('unidade') or ''} "
        f"{unidade.get('endereco') or ''} São Paulo SP"
    )
    return "https://www.google.com/maps/search/?api=1&query=" + busca


# ------------------------------------------------------------ dados
@st.cache_data(ttl=900, max_entries=4, show_spinner=False)
def carregar() -> dict:
    return coletar()


def obter_dados(forcar: bool = False) -> dict | None:
    if forcar:
        carregar.clear()
    try:
        with st.spinner("Consultando a disponibilidade nas unidades..."):
            return carregar()
    except Exception:
        return None


# ------------------------------------------------------------ diálogos
@st.dialog("Apoie o Monitor Mpox SP")
def popup_pix():
    st.write(
        "Esta plataforma é gratuita e mantida de forma independente. "
        "Se ela te ajudou, considere apoiar via Pix com qualquer valor."
    )
    st.write("**Chave Pix (aleatória)** — toque no ícone para copiar:")
    st.code(CHAVE_PIX, language=None)
    st.caption("Confira o nome do recebedor no app do seu banco antes de confirmar.")


@st.dialog("Avise-me quando tiver vacina")
def popup_alerta():
    st.write("Deixe seu e-mail para ser avisado quando uma unidade voltar a ter dose.")
    email = st.text_input("Seu e-mail", placeholder="voce@email.com")
    if st.button("Quero ser avisado", type="primary"):
        email_limpo = email.strip().lower()
        valido = (
            len(email_limpo) <= 254
            and re.fullmatch(
                r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
                r"[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+",
                email_limpo,
            )
        )
        if valido:
            try:
                resposta = requests.post(
                    "https://monitor-mpox-sp.eduarduhsilva2015.workers.dev/alertas",
                    json={"email": email_limpo},
                    timeout=10,
                )
                if resposta.ok:
                    st.success("Cadastro registrado. Você receberá no máximo um e-mail por dia por unidade disponível.")
                    return
            except Exception:
                pass
            DATA_DIR.mkdir(exist_ok=True)
            arquivo = DATA_DIR / "alertas.json"
            lista = []
            if arquivo.exists():
                try:
                    lista = json.loads(arquivo.read_text(encoding="utf-8"))
                except Exception:
                    lista = []
            if email_limpo not in lista and len(lista) < 10000:
                lista.append(email_limpo)
                arquivo.write_text(
                    json.dumps(lista, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
            st.success("Cadastro registrado. Obrigado!")
        else:
            st.error("Confira o e-mail e tente de novo.")


@st.dialog("Detalhes da unidade")
def popup_detalhes(unidade: dict, atualizado_em: str):
    status = unidade.get("status_mpox", "SEM INFORMAÇÃO")
    st.markdown(f"### {esc(unidade.get('unidade'))}")
    st.html(f'<span class="badge {classe_badge(status)}">{esc(status)}</span>')
    st.markdown(
        f"**Endereço:** {esc(unidade.get('endereco'))}  \n"
        f"**Bairro/distrito:** {esc(unidade.get('distrito'))}  \n"
        f"**Região:** {esc(unidade.get('zona'))}  \n"
        f"**Fila na unidade:** {esc(unidade.get('indice_fila'))}  \n"
        f"**Última informação da unidade:** "
        f"{esc(unidade.get('ultima_informacao'))}  \n"
        f"**Consulta realizada em:** {atualizado_em}  \n"
        f"**Fonte:** API De Olho na Fila, Prefeitura de São Paulo"
    )
    if unidade.get("endereco"):
        st.link_button("Abrir no Google Maps", url_mapa(unidade))


# ------------------------------------------------------------ componentes
def cabecalho(atualizado: datetime | None, desatualizado: bool):
    quando = (
        atualizado.strftime("%d/%m/%Y às %H:%M") if atualizado else "—"
    )
    ponto = "ponto velho" if desatualizado else "ponto"
    situacao = (
        "Dados podem estar desatualizados" if desatualizado
        else "Dados atualizados"
    )
    st.html(
        f"""
        <div class="cabecalho">
          <h1>Monitor Mpox SP</h1>
          <div class="sub">Monitoramento da disponibilidade da vacina
          Mpox na rede municipal de saúde de São Paulo.</div>
          <div class="atualizacao"><span class="{ponto}"></span>
          {situacao} · Última atualização:
          <strong>{quando}</strong></div>
        </div>
        """
    )


def indicadores(unidades: list[dict]):
    contagem = {s: 0 for s in STATUS}
    for u in unidades:
        contagem[u.get("status_mpox", "SEM INFORMAÇÃO")] = (
            contagem.get(u.get("status_mpox", "SEM INFORMAÇÃO"), 0) + 1
        )
    cartoes = [
        ("Total de unidades de referência", len(unidades), "TODOS", "#0B4F9C"),
        ("Com vacina disponível", contagem["DISPONÍVEL"], "DISPONÍVEL", CORES["DISPONÍVEL"]),
        ("Sem disponibilidade", contagem["INDISPONÍVEL"], "INDISPONÍVEL", CORES["INDISPONÍVEL"]),
        ("Sem oferta da vacina", contagem["NÃO OFERTADA"], "NÃO OFERTADA", CORES["NÃO OFERTADA"]),
        ("Não localizadas na consulta",
         contagem["NÃO LOCALIZADA NA API"] + contagem["SEM INFORMAÇÃO"],
         "NÃO LOCALIZADA NA API", CORES["SEM INFORMAÇÃO"]),
    ]
    colunas = st.columns(len(cartoes))
    for coluna, (rotulo, numero, filtro, cor) in zip(colunas, cartoes):
        with coluna:
            st.html(
                f'<div class="indicador"><div class="num" '
                f'style="color:{cor}">{numero}</div>'
                f'<div class="rotulo">{rotulo}</div></div>'
            )
            if filtro == "DISPONÍVEL":
                st.html(
                    '<a href="#unidades-disponiveis" '
                    'style="display:flex;align-items:center;'
                    'justify-content:center;min-height:44px;'
                    'border-radius:999px;background:#0A7D42;color:#fff;'
                    'font-weight:700;text-decoration:none;margin-top:10px">'
                    'Ver unidades disponíveis ↓</a>'
                )


def mapa(unidades: list[dict]):
    marcadores = []
    for u in unidades:
        coord = coordenada(u)
        if not coord:
            continue
        status = u.get("status_mpox", "SEM INFORMAÇÃO")
        marcadores.append({
            "lat": coord[0], "lon": coord[1],
            "cor": CORES.get(status, "#65676B"),
            "nome": u.get("unidade") or "",
            "status": status,
            "endereco": u.get("endereco") or "Endereço não informado",
            "bairro": u.get("distrito") or "",
        })
    dados_js = json.dumps(marcadores, ensure_ascii=False)
    (st.iframe if hasattr(st, "iframe") else components.html)(
        f"""
        <link rel="stylesheet"
          href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"
          integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY="
          crossorigin="">
        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"
          integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo="
          crossorigin=""></script>
        <div id="mapa" style="height:480px;border-radius:16px;
             border:1px solid #D9DEE5;"></div>
        <script>
          const mapa = L.map('mapa',{{worldCopyJump:true,minZoom:10,maxZoom:18}}).setView([-23.58,-46.64],11);
          L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',
            {{attribution:'© OpenStreetMap'}}).addTo(mapa);
          const limites=[];
          {dados_js}.forEach(p=>{{
            const m=L.circleMarker([p.lat,p.lon],{{radius:10,color:'#fff',
              weight:2,fillColor:p.cor,fillOpacity:.95}}).addTo(mapa);
            const esc=t=>String(t).replace(/[&<>"']/g,
              c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',
              "'":'&#39;'}}[c]));
            m.bindPopup('<b>'+esc(p.nome)+'</b><br>'+esc(p.status)+'<br>'+
              esc(p.endereco)+(p.bairro?'<br>'+esc(p.bairro):''));
            limites.push([p.lat,p.lon]);
          }});
          if(limites.length) mapa.fitBounds(limites,{{padding:[30,30]}});
          const btn=L.control({{position:'topright'}});
          btn.onAdd=function(){{
            const d=L.DomUtil.create('button');
            d.textContent='📍 Perto de mim';
            d.style.cssText='background:#0B4F9C;color:#fff;border:none;'+
              'border-radius:999px;padding:10px 16px;font-weight:700;'+
              'cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.25)';
            d.onclick=()=>mapa.locate({{setView:true,maxZoom:13}});
            return d;
          }};
          btn.addTo(mapa);
          mapa.on('locationfound',e=>{{
            L.circleMarker(e.latlng,{{radius:8,color:'#fff',weight:2,
              fillColor:'#0B4F9C',fillOpacity:1}}).addTo(mapa)
              .bindPopup('Você está aqui').openPopup();
          }});
        </script>
        """,
        height=500,
    )
    st.caption(
        "Verde: disponível · Vermelho: indisponível · Amarelo: sem oferta · "
        "Cinza: sem informação ou não localizada. Toque num marcador "
        "para ver a unidade."
    )


def cartao_unidade(unidade: dict, atualizado_em: str, indice: int):
    status = unidade.get("status_mpox", "SEM INFORMAÇÃO")
    st.html(
        f"""
        <div class="unidade">
          <div class="nome">{esc(unidade.get('unidade'))}</div>
          <span class="badge {classe_badge(status)}">{esc(status)}</span>
          <div class="meta">
            <strong>Endereço:</strong> {esc(unidade.get('endereco'))}<br>
            <strong>Bairro/distrito:</strong> {esc(unidade.get('distrito'))}
            · <strong>Região:</strong> {esc(unidade.get('zona'))}<br>
            <strong>Última informação:</strong>
            {esc(unidade.get('ultima_informacao'))}
          </div>
        </div>
        """
    )
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Detalhes", key=f"det_{indice}",
                     use_container_width=True):
            popup_detalhes(unidade, atualizado_em)
    with col2:
        if unidade.get("endereco"):
            st.link_button("Google Maps", url_mapa(unidade),
                           use_container_width=True)


def exportar_csv(unidades: list[dict]) -> bytes:
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";")
    escritor.writerow([
        "Unidade", "Situação", "Endereço", "Bairro/distrito",
        "Região", "Fila", "Última informação",
    ])
    def seguro(valor):
        texto = str(valor or "")
        # Neutraliza injecao de formula em planilhas (OWASP).
        return "'" + texto if texto[:1] in "=+-@\t\r" else texto

    for u in unidades:
        escritor.writerow([
            seguro(u.get("unidade")), seguro(u.get("status_mpox")),
            seguro(u.get("endereco")), seguro(u.get("distrito")),
            seguro(u.get("zona")), seguro(u.get("indice_fila")),
            seguro(u.get("ultima_informacao")),
        ])
    return saida.getvalue().encode("utf-8-sig")


# ------------------------------------------------------------ aplicação
def main():
    if "filtro_status" not in st.session_state:
        st.session_state["filtro_status"] = "TODOS"
    if "pagina" not in st.session_state:
        st.session_state["pagina"] = 1

    dados = obter_dados()
    if not dados:
        cabecalho(None, True)
        st.error(
            "Não foi possível consultar a disponibilidade agora. "
            "Tente novamente em alguns minutos ou consulte o site oficial."
        )
        st.link_button("Site oficial De Olho na Fila", URL_OFICIAL)
        if st.button("Tentar novamente", type="primary"):
            obter_dados(forcar=True)
            st.rerun()
        return

    unidades = dados.get("unidades", [])
    try:
        atualizado = datetime.fromisoformat(dados.get("fim_consulta"))
        if atualizado.tzinfo is None:
            atualizado = atualizado.replace(tzinfo=FUSO)
    except Exception:
        atualizado = None
    idade_min = (
        (datetime.now(FUSO) - atualizado).total_seconds() / 60
        if atualizado else 9999
    )
    atualizado_txt = (
        atualizado.strftime("%d/%m/%Y às %H:%M") if atualizado else "—"
    )

    cabecalho(atualizado, idade_min > 60)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        if st.button("Atualizar dados", icon=":material/refresh:",
                     type="primary", use_container_width=True):
            obter_dados(forcar=True)
            st.rerun()
    with col2:
        if st.button("Avise-me", icon=":material/notifications:",
                     use_container_width=True):
            popup_alerta()
    with col3:
        if st.button("Apoiar via Pix", icon=":material/favorite:",
                     use_container_width=True):
            popup_pix()
    with col4:
        st.link_button("Site oficial da Prefeitura", URL_OFICIAL,
                       use_container_width=True)

    aba_geral, aba_unidades, aba_sobre = st.tabs(
        ["Visão geral", "Unidades", "Sobre o monitoramento"]
    )

    with aba_geral:
        st.html('<div class="secao">Situação atual</div>')
        indicadores(unidades)
        st.html('<div class="secao">Mapa das unidades</div>')
        filtro_mapa = st.selectbox(
            "Filtrar mapa por situação",
            ["TODOS"] + STATUS,
            key="filtro_mapa",
        )
        mapa([
            u for u in unidades
            if filtro_mapa == "TODOS"
            or u.get("status_mpox") == filtro_mapa
        ])
        disponiveis = [
            u for u in unidades if u.get("status_mpox") == "DISPONÍVEL"
        ]
        st.html('<div class="secao" id="unidades-disponiveis">Unidades com vacina disponível</div>')
        if disponiveis:
            colunas = st.columns(2)
            for i, u in enumerate(sorted(
                    disponiveis, key=lambda x: normalizar(x.get("unidade")))):
                with colunas[i % 2]:
                    cartao_unidade(u, atualizado_txt, 1000 + i)
        else:
            st.info("Nenhuma unidade com disponibilidade informada nesta consulta.")

    with aba_unidades:
        busca = st.text_input(
            "Pesquisar por unidade ou bairro",
            placeholder="Ex.: Butantã, Penha, Santo Amaro...",
            key="busca",
            on_change=lambda: st.session_state.update(pagina=1),
        )
        col_status, col_zona, col_ordem = st.columns(3)
        with col_status:
            filtro_status = st.selectbox(
                "Situação", ["TODOS"] + STATUS, key="filtro_status",
            )
        zonas = sorted(
            {str(u.get("zona") or "Região não informada") for u in unidades},
            key=normalizar,
        )
        with col_zona:
            filtro_zona = st.selectbox(
                "Região", ["TODAS"] + zonas, key="filtro_zona",
            )
        with col_ordem:
            ordem = st.selectbox(
                "Ordenar por",
                ["Nome (A–Z)", "Nome (Z–A)", "Disponíveis primeiro"],
                key="ordem",
            )

        filtradas = []
        for u in unidades:
            if filtro_status != "TODOS" and u.get("status_mpox") != filtro_status:
                continue
            if filtro_zona != "TODAS" and str(u.get("zona")) != filtro_zona:
                continue
            texto = normalizar(
                f"{u.get('unidade')} {u.get('distrito')} {u.get('endereco')}"
            )
            if busca.strip() and normalizar(busca) not in texto:
                continue
            filtradas.append(u)

        if ordem == "Nome (Z–A)":
            filtradas.sort(key=lambda u: normalizar(u.get("unidade")),
                           reverse=True)
        elif ordem == "Disponíveis primeiro":
            filtradas.sort(key=lambda u: (
                u.get("status_mpox") != "DISPONÍVEL",
                normalizar(u.get("unidade")),
            ))
        else:
            filtradas.sort(key=lambda u: normalizar(u.get("unidade")))

        col_contador, col_limpar, col_csv = st.columns([2, 1, 1])
        with col_contador:
            st.markdown(
                f"**{len(filtradas)} de {len(unidades)} unidades encontradas**"
            )
        with col_limpar:
            def limpar_filtros():
                st.session_state["busca"] = ""
                st.session_state["filtro_status"] = "TODOS"
                st.session_state["filtro_zona"] = "TODAS"
                st.session_state["pagina"] = 1

            st.button(
                "Limpar filtros",
                use_container_width=True,
                on_click=limpar_filtros,
            )
        with col_csv:
            st.download_button(
                "Exportar CSV",
                data=exportar_csv(filtradas),
                file_name="monitor-mpox-unidades.csv",
                mime="text/csv",
                use_container_width=True,
            )

        por_pagina = 10
        total_paginas = max(1, -(-len(filtradas) // por_pagina))
        pagina = min(st.session_state["pagina"], total_paginas)
        inicio = (pagina - 1) * por_pagina
        exibidas = filtradas[inicio:inicio + por_pagina]

        if not exibidas:
            st.info("Nenhuma unidade encontrada com esses critérios.")
        colunas = st.columns(2)
        for i, u in enumerate(exibidas):
            with colunas[i % 2]:
                cartao_unidade(u, atualizado_txt, inicio + i)

        if total_paginas > 1:
            col_ant, col_info, col_prox = st.columns([1, 2, 1])
            with col_ant:
                if st.button("← Anterior", disabled=pagina <= 1,
                             use_container_width=True):
                    st.session_state["pagina"] = pagina - 1
                    st.rerun()
            with col_info:
                st.markdown(
                    f"<div style='text-align:center'>Página {pagina} "
                    f"de {total_paginas}</div>",
                    unsafe_allow_html=True,
                )
            with col_prox:
                if st.button("Próxima →", disabled=pagina >= total_paginas,
                             use_container_width=True):
                    st.session_state["pagina"] = pagina + 1
                    st.rerun()

    with aba_sobre:
        st.markdown(
            f"""
            ### Sobre o monitoramento

            **Objetivo.** Ajudar a população a encontrar unidades de
            referência com vacina Mpox disponível na rede municipal de
            saúde de São Paulo.

            **Origem dos dados.** As informações vêm da API pública do
            [De Olho na Fila]({URL_OFICIAL}), serviço da Prefeitura de
            São Paulo. Nenhum dado é inventado ou simulado: quando uma
            unidade não aparece na consulta, ela é mostrada como
            "não localizada", diferente de "indisponível".

            **Como funciona.** A plataforma consulta a API, identifica
            as 21 unidades de referência para Mpox e classifica cada
            uma pelo campo de disponibilidade do imunizante informado
            pela própria unidade. A situação da fila não determina a
            disponibilidade.

            **Critérios de classificação.**
            - **Disponível:** a unidade informou dose disponível.
            - **Indisponível:** a unidade informou não ter dose.
            - **Sem oferta:** a unidade não oferta o imunizante.
            - **Sem informação / não localizada:** a consulta não
            trouxe registro da unidade; isso não significa falta de dose.

            **Limitações.** A disponibilidade pode mudar a qualquer
            momento e depende da atualização feita por cada unidade no
            sistema da Prefeitura. **Confirme com a unidade antes de
            se deslocar.**

            **Última atualização:** {atualizado_txt}.

            **Fonte oficial:** [{URL_OFICIAL}]({URL_OFICIAL})
            """
        )

    st.html(
        f"""
        <div class="rodape">
          Monitor Mpox SP · Dados da Prefeitura de São Paulo
          (De Olho na Fila) · Atualizado em {atualizado_txt}<br>
          Compartilhe: <a href="{URL_SITE}">{URL_SITE}</a>
        </div>
        """
    )


main()
