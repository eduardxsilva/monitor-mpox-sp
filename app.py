
from __future__ import annotations

import html
import json
import socket
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urlparse
from zoneinfo import ZoneInfo

import requests
import streamlit as st

from scraper import coletar, API_URL
from fundo import FUNDO_B64


# ============================================================
# CONFIGURAÇÕES
# ============================================================

FUSO = ZoneInfo("America/Sao_Paulo")

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ARQUIVO_PUBLICO = DATA_DIR / "monitor_mpox_public.json"

st.set_page_config(
    page_title="Monitor Mpox Município de São Paulo",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# ============================================================
# CSS
# ============================================================

st.markdown(
    """
    <style>
    /* Inspirado no frontend da Meta: fundo cinza-azulado, cards brancos
       arredondados, azul primario, texto quase preto, secundarios neutros,
       botoes em pilula e sombras suaves. */
    :root {
        --mp-primary: #0866FF;
        --mp-primary-text: #0866FF;
        --mp-primary-dark: #0653CC;
        --mp-primary-soft: #E7F0FE;
        --mp-green: #0A7D42;
        --mp-green-soft: #E6F4EA;
        --mp-red: #C81E1E;
        --mp-red-soft: #FDECEC;
        --mp-amber: #8A5A00;
        --mp-amber-soft: #FFF4D6;
        --mp-gray: #65676B;
        --mp-gray-soft: #F0F2F5;
        --mp-border: #DDE1E6;
        --mp-text: #050505;
        --mp-muted: #65676B;
        --mp-surface: #FFFFFF;
        --mp-background: #F0F2F5;
        --mp-shadow: 0 1px 2px rgba(0,0,0,.08), 0 4px 16px rgba(0,0,0,.06);
        --mp-shadow-hover: 0 2px 4px rgba(0,0,0,.10), 0 10px 28px rgba(0,0,0,.10);
    }

    .stApp { background: var(--mp-background); }
    header[data-testid="stHeader"] { background: transparent; }

    html, body, [class*="css"] {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
                     Helvetica, Arial, sans-serif;
        color: var(--mp-text);
    }

    .block-container {
        max-width: 1280px;
        padding-top: 2.2rem;
        padding-bottom: 3rem;
    }

    h1, h2, h3 {
        font-family: inherit !important;
        color: var(--mp-text) !important;
        letter-spacing: -0.02em !important;
    }

    h1 {
        font-size: clamp(1.9rem, 3vw, 2.5rem) !important;
        font-weight: 800 !important;
        line-height: 1.15 !important;
    }

    h2 { font-weight: 700 !important; }
    h3 { font-weight: 700 !important; }

    p, label, input, button, select { font-family: inherit !important; }

    .mp-subtitle {
        color: var(--mp-muted);
        font-size: 1.02rem;
        line-height: 1.6;
        max-width: 68ch;
        margin-bottom: 1.4rem;
    }

    .mp-updated {
        color: var(--mp-muted);
        font-size: .88rem;
        line-height: 1.8;
        margin: .8rem 0 1.3rem;
    }

    .mp-updated strong { color: var(--mp-text); font-weight: 700; }

    .mp-subtitle a {
        color: var(--mp-primary-text);
        font-weight: 700;
        text-decoration: underline;
        text-underline-offset: 3px;
    }

    .mp-subtitle a:hover { text-decoration-thickness: 2px; }

    .mp-notice {
        background: var(--mp-amber-soft);
        border: 1px solid #F0DFA8;
        border-radius: 16px;
        padding: 16px 20px;
        line-height: 1.65;
        font-size: .92rem;
        margin-bottom: 1.7rem;
        color: #5C4300;
    }

    .mp-section-label {
        color: var(--mp-primary-text);
        font-size: .74rem;
        font-weight: 800;
        letter-spacing: .10em;
        text-transform: uppercase;
        margin: 1.5rem 0 .9rem;
    }

    div[data-testid="stMetric"] {
        background: var(--mp-surface);
        border: 1px solid var(--mp-border);
        border-radius: 16px;
        padding: 18px;
        box-shadow: var(--mp-shadow);
    }

    div[data-testid="stMetricLabel"],
    div[data-testid="stMetricLabel"] p {
        color: var(--mp-muted) !important;
        font-size: .84rem;
        font-weight: 600;
    }

    div[data-testid="stMetricValue"],
    div[data-testid="stMetricValue"] div {
        color: var(--mp-text) !important;
        font-weight: 800;
        font-variant-numeric: tabular-nums;
    }

    div[data-testid="stButton"] > button {
        background: var(--mp-primary);
        color: #FFFFFF;
        border: none;
        border-radius: 999px;
        min-height: 44px;
        padding: 0 26px;
        font-weight: 700;
        font-size: .95rem;
        box-shadow: var(--mp-shadow);
        transition: background .15s ease, transform .15s ease, box-shadow .15s ease;
    }

    div[data-testid="stButton"] > button:hover {
        background: var(--mp-primary-dark);
        color: #FFFFFF;
        transform: translateY(-1px);
        box-shadow: var(--mp-shadow-hover);
    }

    div[data-testid="stButton"] > button:active { transform: translateY(0); }

    div[data-testid="stButton"] > button:focus-visible {
        outline: 3px solid rgba(8,102,255,.45);
        outline-offset: 2px;
    }

    .mp-unit-card {
        box-sizing: border-box;
        width: 100%;
        background: var(--mp-surface);
        border: 1px solid var(--mp-border);
        border-radius: 16px;
        padding: 20px;
        margin-bottom: 14px;
        box-shadow: var(--mp-shadow);
        color: var(--mp-text);
        overflow-wrap: anywhere;
        transition: box-shadow .18s ease, transform .18s ease;
    }

    .mp-unit-card:hover {
        box-shadow: var(--mp-shadow-hover);
        transform: translateY(-2px);
    }

    .mp-unit-card.available { border-top: 4px solid var(--mp-green); }
    .mp-unit-card.unavailable { border-top: 4px solid var(--mp-red); }
    .mp-unit-card.warning { border-top: 4px solid #E0A800; }
    .mp-unit-card.neutral { border-top: 4px solid #B0B3B8; }

    .mp-card-link {
        display: block;
        text-decoration: none;
        color: inherit;
    }

    .mp-card-link .mp-unit-card { cursor: pointer; }

    .mp-card-link:focus-visible {
        outline: 3px solid rgba(8,102,255,.55);
        outline-offset: 3px;
        border-radius: 16px;
    }

    .mp-map-details { margin-top: 14px; }

    .mp-map-details summary {
        color: var(--mp-green);
        font-size: .88rem;
        font-weight: 800;
        cursor: pointer;
        padding: 10px 0;
        min-height: 44px;
        display: flex;
        align-items: center;
    }

    .mp-map-details summary:focus-visible {
        outline: 3px solid rgba(8,102,255,.55);
        outline-offset: 2px;
        border-radius: 8px;
    }

    .mp-map-frame {
        width: 100%;
        height: 300px;
        border: 1px solid var(--mp-border);
        border-radius: 12px;
        margin-top: 8px;
    }

    .mp-map-open {
        display: inline-block;
        margin-top: 10px;
        color: var(--mp-primary-text);
        font-weight: 700;
        text-decoration: underline;
        text-underline-offset: 3px;
    }

    .mp-unit-name {
        font-size: 1.02rem;
        font-weight: 800;
        line-height: 1.45;
        margin-bottom: 10px;
        color: var(--mp-text);
    }

    .mp-badge {
        display: inline-block;
        border-radius: 999px;
        padding: 5px 12px;
        font-size: .70rem;
        font-weight: 800;
        letter-spacing: .04em;
        margin-bottom: 11px;
    }

    .mp-badge.available { background: var(--mp-green-soft); color: var(--mp-green); }
    .mp-badge.unavailable { background: var(--mp-red-soft); color: var(--mp-red); }
    .mp-badge.warning { background: var(--mp-amber-soft); color: var(--mp-amber); }
    .mp-badge.neutral { background: var(--mp-gray-soft); color: var(--mp-gray); }

    .mp-unit-location {
        color: var(--mp-primary-text);
        font-size: .84rem;
        font-weight: 700;
        margin-bottom: 15px;
    }

    .mp-info-label {
        color: var(--mp-muted);
        font-size: .66rem;
        font-weight: 800;
        letter-spacing: .09em;
        text-transform: uppercase;
        margin-bottom: 5px;
    }

    .mp-info-value {
        font-size: .86rem;
        line-height: 1.6;
        color: var(--mp-text);
        overflow-wrap: anywhere;
    }

    .mp-info-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 10px;
        margin-top: 15px;
    }

    .mp-info-cell {
        min-width: 0;
        background: var(--mp-gray-soft);
        border-radius: 12px;
        padding: 12px;
    }

    div[data-testid="stSelectbox"] label {
        color: var(--mp-text);
        font-weight: 700;
        font-size: .86rem;
    }

    div[data-testid="stSelectbox"] > div > div {
        background: var(--mp-surface);
        border-radius: 12px;
        border-color: var(--mp-border);
    }

    div[data-testid="stExpander"] {
        background: var(--mp-surface);
        border: 1px solid var(--mp-border);
        border-radius: 16px;
        box-shadow: var(--mp-shadow);
    }

    .mp-footer {
        margin-top: 3.5rem;
        border-top: 1px solid var(--mp-border);
        padding: 30px 0 10px;
        text-align: center;
    }

    .mp-footer-accent {
        width: 58px;
        height: 4px;
        border-radius: 999px;
        background: linear-gradient(90deg, #0866FF, #00A2FF, #7B61FF);
        margin: 0 auto 18px;
    }

    .mp-footer-message {
        font-size: 1.2rem;
        font-weight: 800;
        letter-spacing: -.02em;
        color: var(--mp-text);
        margin-bottom: 14px;
    }

    .mp-footer-disclaimer {
        max-width: 850px;
        margin: 0 auto;
        color: var(--mp-muted);
        font-size: .78rem;
        line-height: 1.75;
    }

    @media (prefers-reduced-motion: reduce) {
        * { transition: none !important; animation: none !important; }
        .mp-unit-card:hover, div[data-testid="stButton"] > button:hover {
            transform: none;
        }
    }

    @media (max-width: 700px) {
        .block-container { padding: 1.3rem 1rem 2rem; }
        .mp-info-grid { grid-template-columns: 1fr; }
        .mp-unit-card { padding: 16px; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# Tema: segue o tema escolhido no Streamlit/navegador (claro/escuro).
try:
    _tema = st.context.theme.type
except Exception:
    _tema = "light"

_veu = "rgba(24,25,26,.86), rgba(24,25,26,.92)" if _tema == "dark" else "rgba(240,242,245,.90), rgba(240,242,245,.94)"
st.markdown(
    f"""
    <style>
    .stApp {{
        background:
            linear-gradient({_veu}),
            url("data:image/jpeg;base64,{FUNDO_B64}")
            center / cover fixed no-repeat;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

if _tema == "dark":
    st.markdown(
        """
        <style>
        :root {
            --mp-primary: #0866FF;
            --mp-primary-text: #5AA2FF;
            --mp-primary-dark: #2D88FF;
            --mp-primary-soft: #1C2B45;
            --mp-green: #4CC38A;
            --mp-green-soft: #14301F;
            --mp-red: #FF7A72;
            --mp-red-soft: #3A1D1D;
            --mp-amber: #F5C451;
            --mp-amber-soft: #33290E;
            --mp-gray: #B0B3B8;
            --mp-gray-soft: #3A3B3C;
            --mp-border: #3E4042;
            --mp-text: #E4E6EB;
            --mp-muted: #B0B3B8;
            --mp-surface: #242526;
            --mp-background: #18191A;
            --mp-shadow: 0 1px 2px rgba(0,0,0,.4), 0 4px 16px rgba(0,0,0,.3);
            --mp-shadow-hover: 0 2px 4px rgba(0,0,0,.45), 0 10px 28px rgba(0,0,0,.4);
        }
        .mp-notice { border-color: #5C4A12; color: #F5D67A; }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

def agora() -> datetime:
    return datetime.now(FUSO)


def normalizar_texto(valor: Any) -> str:
    texto = unicodedata.normalize("NFKD", str(valor or ""))
    texto = "".join(
        c for c in texto
        if not unicodedata.combining(c)
    )
    return " ".join(texto.upper().split())


def escapar(
    valor: Any,
    padrao: str = "Não informado"
) -> str:
    texto = (
        padrao
        if valor is None or str(valor).strip() == ""
        else str(valor)
    )
    return html.escape(texto, quote=True)


def formatar_ultima_informacao(valor: Any) -> str:
    if valor is None or str(valor).strip() == "":
        return "Não informada"

    texto = str(valor).strip()

    formatos = (
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y às %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
    )

    for formato in formatos:
        try:
            data = datetime.strptime(texto, formato)
            return data.strftime("%d/%m/%Y às %H:%M")
        except ValueError:
            continue

    return texto


# ============================================================
# CARREGAMENTO DO JSON GERADO PELO SCRAPER
# ============================================================

def carregar_dados_publicos() -> dict | None:

    if not ARQUIVO_PUBLICO.exists():
        return None

    try:
        with ARQUIVO_PUBLICO.open(
            "r",
            encoding="utf-8"
        ) as arquivo:
            dados_json = json.load(arquivo)

        if not isinstance(dados_json, dict):
            return None

        unidades_json = dados_json.get("unidades")

        if not isinstance(unidades_json, list):
            return None

        unidades = []

        for unidade in unidades_json:

            if not isinstance(unidade, dict):
                continue

            unidades.append({
                "id": unidade.get("id_api"),
                "cnes": unidade.get("cnes"),
                "unidade": unidade.get("unidade"),
                "endereco": unidade.get("endereco"),
                "distrito": unidade.get("distrito"),
                "zona": unidade.get("zona"),
                "indice_fila": unidade.get("indice_fila"),
                "ultima_informacao": unidade.get(
                    "ultima_informacao"
                ),
                "status_mpox": unidade.get(
                    "status_mpox",
                    "SEM INFORMAÇÃO"
                ),
            })

        data_consulta = dados_json.get("fim_consulta")

        try:
            consultado_em = (
                datetime.fromisoformat(data_consulta)
                if data_consulta
                else None
            )
        except (TypeError, ValueError):
            consultado_em = None

        return {
            "total_registros_api": dados_json.get(
                "total_unidades_api",
                dados_json.get("total_localizadas_api", 0)
            ),
            "unidades": unidades,
            "consultado_em": consultado_em,
        }

    except (
        OSError,
        json.JSONDecodeError,
        TypeError,
        ValueError,
    ):
        return None


# ============================================================
# DIAGNÓSTICO DE CONECTIVIDADE
# ============================================================

def diagnosticar_conectividade() -> dict:

    resultado = {
        "url": API_URL,
        "dominio": None,
        "dns_ok": False,
        "enderecos_ip": [],
        "dns_erro": None,
        "tcp_ok": False,
        "tcp_erro": None,
        "http_ok": False,
        "http_status": None,
        "http_tempo": None,
        "http_erro": None,
    }

    partes = urlparse(API_URL)
    host = partes.hostname
    porta = partes.port or 443

    resultado["dominio"] = host

    # --------------------------------------------------------
    # 1. DNS
    # --------------------------------------------------------

    inicio = time.perf_counter()

    try:
        enderecos = socket.getaddrinfo(
            host,
            porta,
            type=socket.SOCK_STREAM
        )

        ips = sorted({
            item[4][0]
            for item in enderecos
        })

        resultado["dns_ok"] = True
        resultado["enderecos_ip"] = ips

    except Exception as erro:
        resultado["dns_erro"] = (
            f"{type(erro).__name__}: {erro}"
        )

    resultado["dns_tempo"] = round(
        time.perf_counter() - inicio,
        3
    )

    # --------------------------------------------------------
    # 2. CONEXÃO TCP
    # --------------------------------------------------------

    if resultado["dns_ok"]:

        inicio = time.perf_counter()

        try:
            conexao = socket.create_connection(
                (host, porta),
                timeout=5
            )

            conexao.close()

            resultado["tcp_ok"] = True

        except Exception as erro:
            resultado["tcp_erro"] = (
                f"{type(erro).__name__}: {erro}"
            )

        resultado["tcp_tempo"] = round(
            time.perf_counter() - inicio,
            3
        )

    # --------------------------------------------------------
    # 3. REQUISIÇÃO HTTP
    # --------------------------------------------------------

    if resultado["dns_ok"]:

        inicio = time.perf_counter()

        try:
            resposta = requests.get(
                API_URL,
                timeout=(5, 8),
                headers={
                    "User-Agent": "Monitor-Mpox-SP/1.0"
                },
                stream=True,
            )

            resultado["http_status"] = resposta.status_code
            resultado["http_ok"] = (
                200 <= resposta.status_code < 300
            )

            resposta.close()

        except requests.exceptions.RequestException as erro:
            resultado["http_erro"] = (
                f"{type(erro).__name__}: {erro}"
            )

        except Exception as erro:
            resultado["http_erro"] = (
                f"{type(erro).__name__}: {erro}"
            )

        resultado["http_tempo"] = round(
            time.perf_counter() - inicio,
            3
        )

    return resultado


def exibir_diagnostico(diagnostico: dict) -> None:

    with st.expander(
        "Diagnóstico técnico de conexão com a API",
        expanded=True
    ):

        st.caption(
            "Verificação executada pelo servidor onde o Streamlit está hospedado."
        )

        st.code(
            diagnostico.get("url", ""),
            language="text"
        )

        st.markdown("**1. Resolução DNS**")

        if diagnostico.get("dns_ok"):

            st.success(
                "DNS funcionando — domínio resolvido."
            )

            st.write(
                "Endereços IP:",
                ", ".join(
                    diagnostico.get("enderecos_ip", [])
                )
            )

            st.caption(
                f"Tempo: {diagnostico.get('dns_tempo')} segundos"
            )

        else:

            st.error(
                "Falha na resolução DNS."
            )

            st.code(
                diagnostico.get("dns_erro") or "Erro não identificado"
            )

        st.divider()

        st.markdown("**2. Conexão TCP / HTTPS**")

        if diagnostico.get("tcp_ok"):

            st.success(
                "Conexão TCP estabelecida na porta HTTPS."
            )

        elif diagnostico.get("dns_ok"):

            st.error(
                "Não foi possível estabelecer conexão TCP."
            )

            st.code(
                diagnostico.get("tcp_erro") or "Erro não identificado"
            )

        else:

            st.warning(
                "Teste TCP não executado porque o DNS falhou."
            )

        if diagnostico.get("tcp_tempo") is not None:
            st.caption(
                f"Tempo: {diagnostico['tcp_tempo']} segundos"
            )

        st.divider()

        st.markdown("**3. Resposta HTTP da API**")

        if diagnostico.get("http_ok"):

            st.success(
                f"API respondeu com HTTP {diagnostico['http_status']}."
            )

        elif diagnostico.get("http_status") is not None:

            st.error(
                f"API respondeu com HTTP {diagnostico['http_status']}."
            )

        elif diagnostico.get("http_erro"):

            st.error(
                "Não foi possível obter uma resposta HTTP."
            )

            st.code(
                diagnostico["http_erro"]
            )

        else:

            st.warning(
                "Teste HTTP não executado."
            )

        if diagnostico.get("http_tempo") is not None:
            st.caption(
                f"Tempo: {diagnostico['http_tempo']} segundos"
            )

        st.divider()

        st.markdown("**Interpretação**")

        if not diagnostico.get("dns_ok"):

            st.warning(
                "O servidor não conseguiu resolver o domínio. "
                "O problema está na resolução DNS ou no acesso ao domínio."
            )

        elif not diagnostico.get("tcp_ok"):

            st.warning(
                "O domínio foi resolvido, mas a conexão TCP falhou. "
                "Pode existir bloqueio de rede, restrição de saída ou "
                "indisponibilidade do servidor de destino."
            )

        elif diagnostico.get("http_status") in (401, 403):

            st.warning(
                "A conexão foi estabelecida, mas o servidor recusou "
                "a requisição. É necessário verificar autenticação ou "
                "regras de acesso da API."
            )

        elif diagnostico.get("http_status") == 404:

            st.warning(
                "O servidor respondeu, mas não encontrou o recurso solicitado."
            )

        elif diagnostico.get("http_ok"):

            st.info(
                "A API respondeu ao diagnóstico. Se a coleta principal "
                "falhou, verifique o processamento, a validação dos dados "
                "ou uma possível falha intermitente."
            )

        else:

            st.warning(
                "A conexão foi parcialmente estabelecida, mas a resposta "
                "HTTP não confirmou o funcionamento da API."
            )


# ============================================================
# EXECUÇÃO DA COLETA
# ============================================================

def executar_coleta() -> dict:

    resultado = coletar()

    if not isinstance(resultado, dict):
        raise ValueError(
            "O scraper não retornou um resultado válido."
        )

    dados = carregar_dados_publicos()

    if dados is None:
        raise ValueError(
            "A coleta terminou, mas o JSON público "
            "não pôde ser carregado."
        )

    return dados


# ============================================================
# CABEÇALHO
# ============================================================

st.title("Monitor Mpox Município de São Paulo")

st.html(
    """
    <div class="mp-subtitle">
        Acompanhe as informações de disponibilidade da vacina Mpox
        nas unidades de referência monitoradas na cidade de São Paulo.
        Para conferir individualmente por local, consulte também o site
        oficial da Prefeitura:
        <a href="https://deolhonafila.prefeitura.sp.gov.br/"
           target="_blank" rel="noopener noreferrer">
            De Olho na Fila</a>.
    </div>
    """
)


# ============================================================
# CONTROLE DE ATUALIZAÇÃO
# ============================================================

CHAVE_PIX = "71a2e72d-a224-485d-81bf-2f6684528eb3"


@st.dialog("Apoie o Monitor Mpox")
def popup_pix():
    st.write(
        "Este site é gratuito e mantido de forma independente. "
        "Se ele te ajudou, considere apoiar via Pix com qualquer valor. "
        "O apoio cobre o tempo de manutenção e monitoramento das unidades."
    )
    st.write("**Chave Pix (aleatória)** — toque no ícone para copiar:")
    st.code(CHAVE_PIX, language=None)
    st.caption(
        "Confira o nome do recebedor no app do seu banco antes de confirmar."
    )


col_consulta, col_apoio, col_horario = st.columns(
    [1, 1, 2],
    vertical_alignment="center",
)

with col_apoio:
    if st.button(
        "Apoiar via Pix",
        icon=":material/favorite:",
        use_container_width=True,
    ):
        popup_pix()

with col_consulta:

    atualizar = st.button(
        "Consultar em tempo real",
        icon=":material/refresh:",
        type="primary",
        use_container_width=True,
    )

with col_horario:

    consulta_anterior = st.session_state.get("consulta_em")

    if isinstance(consulta_anterior, datetime):
        st.caption(
            "Última consulta: "
            + consulta_anterior.strftime(
                "%d/%m/%Y às %H:%M:%S"
            )
        )


# ============================================================
# COLETA AUTOMÁTICA
# ============================================================

primeira_consulta = (
    not st.session_state.get(
        "coleta_inicial_executada",
        False
    )
)

if primeira_consulta or atualizar:

    st.session_state["coleta_inicial_executada"] = True
    st.session_state["diagnostico_rede"] = None

    try:

        with st.spinner(
            "Consultando a API da Prefeitura e atualizando os dados..."
        ):

            novos_dados = executar_coleta()

        st.session_state["dados_api"] = novos_dados

        st.session_state["consulta_em"] = (
            novos_dados["consultado_em"]
        )

        st.session_state["erro_api"] = None
        st.session_state["diagnostico_rede"] = None

        if atualizar:
            st.toast(
                "Dados atualizados diretamente da API.",
                icon="✅"
            )

    except Exception as erro:

        st.session_state["erro_api"] = (
            f"{type(erro).__name__}: {erro}"
        )

        # Diagnóstico executado somente quando a coleta falhar.
        with st.spinner(
            "A coleta falhou. Verificando a conectividade do servidor..."
        ):

            try:
                st.session_state["diagnostico_rede"] = (
                    diagnosticar_conectividade()
                )

            except Exception as erro_diagnostico:

                st.session_state["diagnostico_rede"] = {
                    "erro_geral": (
                        f"{type(erro_diagnostico).__name__}: "
                        f"{erro_diagnostico}"
                    )
                }

        # Recupera dados existentes apenas no ambiente local
        # da aplicação, se estiverem disponíveis.
        dados_anteriores = carregar_dados_publicos()

        if dados_anteriores is not None:

            st.session_state["dados_api"] = dados_anteriores

            st.session_state["consulta_em"] = (
                dados_anteriores["consultado_em"]
            )


# ============================================================
# RESULTADO DA COLETA E DIAGNÓSTICO
# ============================================================

if st.session_state.get("erro_api"):

    st.error(
        "Não foi possível concluir a consulta à API da Prefeitura."
    )

    st.code(
        st.session_state["erro_api"],
        language="text"
    )

    diagnostico = st.session_state.get("diagnostico_rede")

    if diagnostico:

        if diagnostico.get("erro_geral"):

            st.error(
                diagnostico["erro_geral"]
            )

        else:

            exibir_diagnostico(diagnostico)


# ============================================================
# CARREGAMENTO DOS DADOS
# ============================================================

dados = st.session_state.get("dados_api")

if dados is None:

    st.error(
        "Não há dados disponíveis para exibição. "
        "A consulta à API não foi concluída."
    )

    st.stop()


# ============================================================
# TRATAMENTO DOS DADOS
# ============================================================

unidades = dados.get("unidades", [])

contagem = {
    "DISPONÍVEL": 0,
    "INDISPONÍVEL": 0,
    "NÃO OFERTADA": 0,
    "SEM INFORMAÇÃO": 0,
    "NÃO LOCALIZADA NA API": 0,
}

for unidade in unidades:

    status = unidade.get(
        "status_mpox",
        "SEM INFORMAÇÃO"
    )

    if status in contagem:
        contagem[status] += 1
    else:
        contagem["SEM INFORMAÇÃO"] += 1


# ============================================================
# INFORMAÇÕES DA CONSULTA
# ============================================================

consultado_em = dados.get("consultado_em")

if isinstance(consultado_em, datetime):

    horario_consulta = consultado_em.strftime(
        "%d/%m/%Y às %H:%M:%S"
    )

else:
    horario_consulta = "Não disponível"


total_registros = int(
    dados.get("total_registros_api", 0) or 0
)

st.html(
    f"""
    <div class="mp-updated">
        <strong>Fonte:</strong>
        API pública De Olho na Fila da Prefeitura de São Paulo<br>

        <strong>Consulta realizada:</strong>
        {escapar(horario_consulta)}<br>

        <strong>Registros recebidos da API:</strong>
        {total_registros}
    </div>
    """
)


# ============================================================
# AVISO INFORMATIVO
# ============================================================

st.html(
    """
    <div class="mp-notice">
        <strong>Importante:</strong>
        A classificação de disponibilidade é uma interpretação provisória
        dos códigos retornados pela API. A informação não garante estoque
        nem atendimento. Confirme diretamente com a unidade antes de
        se deslocar.
    </div>
    """
)


# ============================================================
# RESUMO INFORMATIVO
# ============================================================

st.html(
    '<span class="mp-section-label">'
    'Resumo da disponibilidade'
    '</span>'
)

m1, m2, m3, m4 = st.columns(4)

m1.metric(
    "Unidades com registro Mpox",
    len(unidades)
)

m2.metric(
    "Disponíveis",
    contagem["DISPONÍVEL"]
)

m3.metric(
    "Indisponíveis",
    contagem["INDISPONÍVEL"]
)

m4.metric(
    "Não ofertadas",
    contagem["NÃO OFERTADA"]
)


# ============================================================
# ESTILIZAÇÃO DOS STATUS
# ============================================================

def estilo_status(status: str) -> tuple[str, str]:

    estilos = {
        "DISPONÍVEL": (
            "available",
            "available"
        ),

        "INDISPONÍVEL": (
            "unavailable",
            "unavailable"
        ),

        "NÃO OFERTADA": (
            "warning",
            "warning"
        ),

        "SEM INFORMAÇÃO": (
            "neutral",
            "neutral"
        ),

        "NÃO LOCALIZADA NA API": (
            "neutral",
            "neutral"
        ),
    }

    return estilos.get(
        status,
        ("neutral", "neutral")
    )


# ============================================================
# APRESENTAÇÃO DOS CARDS
# ============================================================

def exibir_unidade(unidade: dict) -> None:

    status = unidade.get(
        "status_mpox",
        "SEM INFORMAÇÃO"
    )

    classe_card, classe_badge = estilo_status(status)

    nome = escapar(
        unidade.get("unidade"),
        "Unidade não identificada"
    )

    endereco = escapar(
        unidade.get("endereco"),
        "Endereço não informado"
    )

    distrito = escapar(
        unidade.get("distrito"),
        "Distrito não informado"
    )

    zona = escapar(
        unidade.get("zona"),
        "Região não informada"
    )

    fila = escapar(
        unidade.get("indice_fila"),
        "Não informado"
    )

    ultima = escapar(
        formatar_ultima_informacao(
            unidade.get("ultima_informacao")
        )
    )

    disponivel = classe_card == "available"
    busca_mapa = quote_plus(
        f"{unidade.get('unidade') or ''} "
        f"{unidade.get('endereco') or ''} São Paulo SP"
    )
    url_mapa = (
        "https://www.google.com/maps/search/?api=1&query=" + busca_mapa
    )
    url_embed = (
        "https://www.google.com/maps?q=" + busca_mapa + "&output=embed"
    )
    dica_mapa = (
        f"""
        <details class="mp-map-details">
            <summary>📍 Ver mapa da unidade</summary>
            <iframe class="mp-map-frame" src="{url_embed}"
                loading="lazy" allowfullscreen
                referrerpolicy="no-referrer-when-downgrade"
                title="Mapa de {nome}"></iframe>
            <a class="mp-map-open" href="{url_mapa}" target="_blank"
               rel="noopener noreferrer">Abrir no Google Maps e traçar rota</a>
        </details>
        """
        if disponivel else ""
    )

    card = f"""
    <div class="mp-unit-card {classe_card}">

        <div class="mp-unit-name">
            {nome}
        </div>

        <span class="mp-badge {classe_badge}">
            {escapar(status)}
        </span>

        <div class="mp-unit-location">
            {zona} · {distrito}
        </div>

        <div class="mp-info-label">
            Endereço
        </div>

        <div class="mp-info-value">
            {endereco}
        </div>

        <div class="mp-info-grid">

            <div class="mp-info-cell">
                <div class="mp-info-label">
                    Fila
                </div>

                <div class="mp-info-value">
                    {fila}
                </div>
            </div>

            <div class="mp-info-cell">
                <div class="mp-info-label">
                    Última informação da unidade
                </div>

                <div class="mp-info-value">
                    {ultima}
                </div>
            </div>

        </div>

        {dica_mapa}
    </div>
    """

    st.html(card)


def exibir_lista_unidades(lista: list[dict]) -> None:

    if not lista:
        st.info(
            "Nenhuma unidade encontrada com os critérios selecionados."
        )
        return

    colunas = st.columns(2)

    for indice, unidade in enumerate(lista):

        with colunas[indice % 2]:
            exibir_unidade(unidade)


# ============================================================
# LOCAIS DISPONÍVEIS
# ============================================================

st.html(
    '<div class="mp-section-label">'
    'Locais com disponibilidade informada'
    '</div>'
)

disponiveis = [
    unidade
    for unidade in unidades
    if unidade.get("status_mpox") == "DISPONÍVEL"
]

disponiveis.sort(
    key=lambda u: normalizar_texto(
        u.get("unidade", "")
    )
)

if disponiveis:

    st.markdown(
        f"**{len(disponiveis)} unidades com disponibilidade.**"
    )

    exibir_lista_unidades(disponiveis)

else:

    st.info(
        "A consulta atual não identificou unidades "
        "com disponibilidade informada para Mpox."
    )


st.divider()


# ============================================================
# FILTROS
# ============================================================

st.html(
    '<span class="mp-section-label">'
    'Consultar todas as unidades identificadas'
    '</span>'
)

opcoes_status = [
    "TODOS",
    "DISPONÍVEL",
    "INDISPONÍVEL",
    "NÃO OFERTADA",
    "SEM INFORMAÇÃO",
    "NÃO LOCALIZADA NA API",
]

zonas = sorted(
    {
        str(
            unidade.get("zona")
            or "Região não informada"
        )
        for unidade in unidades
    },
    key=normalizar_texto
)

col_status, col_zona = st.columns(2)

with col_status:

    filtro_status = st.selectbox(
        "Disponibilidade",
        options=opcoes_status,
        index=0
    )

with col_zona:

    filtro_zona = st.selectbox(
        "Região",
        options=["TODAS"] + zonas
    )


# ============================================================
# APLICAÇÃO DOS FILTROS
# ============================================================

filtradas = []

for unidade in unidades:

    status = unidade.get(
        "status_mpox",
        "SEM INFORMAÇÃO"
    )

    zona = str(
        unidade.get("zona")
        or "Região não informada"
    )

    corresponde_status = (
        filtro_status == "TODOS"
        or status == filtro_status
    )

    corresponde_zona = (
        filtro_zona == "TODAS"
        or zona == filtro_zona
    )

    if corresponde_status and corresponde_zona:
        filtradas.append(unidade)


filtradas.sort(
    key=lambda u: normalizar_texto(
        u.get("unidade", "")
    )
)


# ============================================================
# RESULTADOS FILTRADOS
# ============================================================

st.markdown("### Resultado da consulta")

st.markdown(
    f"**{len(filtradas)} de {len(unidades)} unidades exibidas**"
)

exibir_lista_unidades(filtradas)


# ============================================================
# RODAPÉ
# ============================================================

st.html(
    """
    <div class="mp-footer">

        <div class="mp-footer-accent"></div>

        <div class="mp-footer-message">
            cuidem-se. previnam-se. venceremos!
        </div>

        <div class="mp-footer-disclaimer">
            Este monitor tem finalidade exclusivamente informativa.
            Os dados são obtidos diretamente de uma API pública da
            Prefeitura de São Paulo e podem apresentar atrasos ou
            inconsistências. As classificações de disponibilidade
            são interpretações provisórias dos códigos retornados
            pela API e não representam confirmação de estoque,
            agendamento ou garantia de vacinação.
            Confirme diretamente com a unidade antes de se deslocar.
        </div>

    </div>
    """
)
