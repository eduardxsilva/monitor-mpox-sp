
from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests


# ============================================================
# CONFIGURAÇÕES
# ============================================================

API_URL = "https://deolhonafila-api.smsprefeiturasp.com.br/api/dados"

# Proxy Cloudflare Worker (testado em 23/12/2026: colo GRU, HTTP 200,
# 504 registros em 123 ms). Streamlit Cloud/Render sofrem ConnectTimeout
# direto na API; o Worker alcanca. Chave via variavel de ambiente/secret.
PROXY_URL = os.environ.get(
    "PROXY_URL",
    "https://monitor-mpox-sp.eduarduhsilva2015.workers.dev/dados",
)
PROXY_KEY = os.environ.get("PROXY_KEY", "")

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

# Arquivo interno: não publicar no GitHub.
INTERNAL_FILE = DATA_DIR / "monitor_mpox.json"

# Arquivo sanitizado: será consumido pelo dashboard.
PUBLIC_FILE = DATA_DIR / "monitor_mpox_public.json"

TIMEOUT = 40
MIN_API_RECORDS = 100

FUSO = ZoneInfo("America/Sao_Paulo")

MPOX_LABEL = "MPOX - 1ª DOSE - SERVIÇOS DE REFERÊNCIA"

# ATENÇÃO:
# Códigos ainda não validados documentalmente pela Prefeitura.
STATUS_DISPONIBILIDADE = {
    0: "INDISPONÍVEL",
    1: "DISPONÍVEL",
    2: "NÃO OFERTADA",
}


# ============================================================
# CADASTRO DAS 21 UNIDADES
# ============================================================

UNIDADES_OFICIAIS = [
    {
        "nome": "SAE Cidade Líder II",
        "zona": "LESTE",
        "aliases": ["SAE IST AIDS CIDADE LIDER II"],
    },
    {
        "nome": "SAE Fidelis Ribeiro",
        "zona": "LESTE",
        "aliases": ["SAE IST AIDS FIDELIS RIBEIRO"],
    },
    {
        "nome": "SAE São Mateus",
        "zona": "LESTE",
        "aliases": ["SAE IST AIDS SAO MATEUS"],
    },
    {
        "nome": "SAE Nossa Senhora do Ó",
        "zona": "NORTE",
        "aliases": ["SAE IST AIDS NOSSA SENHORA DO O"],
    },
    {
        "nome": "SAE Santana - Marcos Lutemberg",
        "zona": "NORTE",
        "aliases": ["SAE IST AIDS SANTANA MARCOS LUTEMBERG"],
    },
    {
        "nome": "SAE Campos Elíseos",
        "zona": "NORTE",
        "aliases": ["SAE IST AIDS CAMPOS ELISEOS"],
    },
    {
        "nome": "SAE Lapa - Paulo César Bonfim",
        "zona": "OESTE",
        "aliases": ["SAE IST AIDS LAPA PAULO CESAR BONFIM"],
    },
    {
        "nome": "SAE Butantã",
        "zona": "OESTE",
        "aliases": ["SAE IST AIDS BUTANTA"],
    },
    {
        "nome": "CRIE Instituto de Infectologia Emílio Ribas",
        "zona": "OESTE",
        "aliases": [
            "CRIE INSTITUTO DE INFECTOLOGIA EMILIO RIBAS",
            "INSTITUTO DE INFECTOLOGIA EMILIO RIBAS",
        ],
    },
    {
        "nome": "CRIE Hospital das Clínicas FMUSP",
        "zona": "OESTE",
        "aliases": [
            "CRIE HOSPITAL DAS CLINICAS FMUSP",
            "HOSPITAL DAS CLINICAS FMUSP",
        ],
    },
    {
        "nome": "SAE Jardim Mitsutani",
        "zona": "SUL",
        "aliases": ["SAE IST AIDS JARDIM MITSUTANI"],
    },
    {
        "nome": "SAE Cidade Dutra",
        "zona": "SUL",
        "aliases": ["SAE IST AIDS CIDADE DUTRA"],
    },
    {
        "nome": "SAE M Boi Mirim",
        "zona": "SUL",
        "aliases": ["SAE IST AIDS M BOI MIRIM"],
    },
    {
        "nome": "SAE Santo Amaro - Dra. Denize Dornelas",
        "zona": "SUL",
        "aliases": [
            "SAE IST AIDS SANTO AMARO DRA DENIZE DORNELAS DE OLIVEIRA"
        ],
    },
    {
        "nome": "SAE Ipiranga - Dr. José Francisco de Araújo",
        "zona": "SUDESTE",
        "aliases": ["SAE IST AIDS IPIRANGA JOSE F ARAUJO"],
    },
    {
        "nome": "SAE Penha / Hospital Dia Penha",
        "zona": "SUDESTE",
        "aliases": ["HOSPITAL DIA PENHA HATIRO SHIMOMOTO"],
    },
    {
        "nome": "SAE Herbert de Souza Betinho",
        "zona": "SUDESTE",
        "aliases": ["SAE IST AIDS HERBERT DE SOUZA BETINHO"],
    },
    {
        "nome": "SAE Vila Prudente - Shirlei Mariotti",
        "zona": "SUDESTE",
        "aliases": ["SAE IST AIDS VILA PRUDENTE"],
    },
    {
        "nome": "SAE Jabaquara",
        "zona": "SUDESTE",
        "aliases": ["SAE IST AIDS JABAQUARA"],
    },
    {
        "nome": "CRT DST/AIDS São Paulo",
        "zona": "SUDESTE",
        "aliases": [
            "CRT DST AIDS SAO PAULO",
            "CENTRO DE REFERENCIA E TREINAMENTO DST AIDS",
        ],
    },
    {
        "nome": "CRIE UNIFESP",
        "zona": "SUDESTE",
        "aliases": [
            "CRIE UNIFESP",
            "UNIVERSIDADE FEDERAL DE SAO PAULO",
        ],
    },
]


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

def agora_sp() -> datetime:
    return datetime.now(FUSO)


def normalizar(texto: str) -> str:
    texto = str(texto or "").upper().strip()

    texto = unicodedata.normalize("NFKD", texto)

    texto = "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(caractere)
    )

    return re.sub(r"\s+", " ", texto)


def carregar_vacinas(valor) -> dict:
    if isinstance(valor, dict):
        return valor

    if isinstance(valor, str):
        try:
            resultado = json.loads(valor)

            if isinstance(resultado, dict):
                return resultado

        except json.JSONDecodeError:
            pass

    return {}


def localizar_unidade(unidade_api: dict, cadastro: dict) -> bool:
    nome_api = normalizar(unidade_api.get("unidade", ""))

    if not nome_api:
        return False

    return any(
        normalizar(alias) in nome_api
        for alias in cadastro["aliases"]
    )


def extrair_mpox(unidade: dict) -> dict:
    vacinas = carregar_vacinas(unidade.get("vacinas"))

    for vacina in vacinas.values():

        if not isinstance(vacina, dict):
            continue

        nome_vacina = str(vacina.get("vacina", "")).strip()

        if normalizar(nome_vacina) != normalizar(MPOX_LABEL):
            continue

        codigo = vacina.get("disponibilidade")

        try:
            codigo = int(codigo)
        except (TypeError, ValueError):
            codigo = None

        status = STATUS_DISPONIBILIDADE.get(
            codigo,
            "CÓDIGO NÃO RECONHECIDO"
        )

        return {
            "vacina": nome_vacina,
            "codigo_disponibilidade": codigo,
            "status_mpox": status,
            "classificacao_provisoria": codigo in STATUS_DISPONIBILIDADE,
        }

    return {
        "vacina": None,
        "codigo_disponibilidade": None,
        "status_mpox": "SEM INFORMAÇÃO",
        "classificacao_provisoria": False,
    }


# ============================================================
# CONSULTA À API
# ============================================================

def _buscar(url: str, headers: dict):
    with requests.Session() as session:
        resposta = session.get(url, headers=headers, timeout=TIMEOUT)
        resposta.raise_for_status()
        return resposta.json()


def consultar_api() -> list:

    headers = {
        "Accept": "application/json",
        "User-Agent": "MonitorMpoxSP/2.0",
    }

    dados = None
    if PROXY_URL:
        try:
            headers_proxy = dict(headers)
            if PROXY_KEY:
                headers_proxy["X-API-Key"] = PROXY_KEY
            envelope = _buscar(PROXY_URL, headers_proxy)
            dados = envelope.get("dados") if isinstance(envelope, dict) else None
            if not isinstance(dados, list):
                raise ValueError("Proxy retornou formato inesperado.")
        except Exception as erro_proxy:
            # Nao mascarar: se o proxy falhar, o erro dele e o diagnostico
            # util (401 = chave, 502/504 = API). Consulta direta so como
            # reserva, e se ela tambem falhar, mostrar os dois erros.
            try:
                dados = _buscar(API_URL, headers)
            except Exception as erro_direto:
                raise RuntimeError(
                    f"Proxy Cloudflare falhou ({type(erro_proxy).__name__}: "
                    f"{erro_proxy}); consulta direta tambem falhou "
                    f"({type(erro_direto).__name__}: {erro_direto})"
                ) from erro_direto

    if not isinstance(dados, list):
        raise ValueError("A API não retornou uma lista.")

    if len(dados) < MIN_API_RECORDS:
        raise ValueError(
            f"Resposta incompleta: {len(dados)} registros recebidos. "
            f"Mínimo esperado: {MIN_API_RECORDS}."
        )

    registros_validos = [
        item for item in dados
        if isinstance(item, dict)
        and isinstance(item.get("unidade"), str)
    ]

    if len(registros_validos) < MIN_API_RECORDS:
        raise ValueError(
            "A resposta da API contém registros inválidos."
        )

    return registros_validos


# ============================================================
# VALIDAÇÃO DOS RESULTADOS
# ============================================================

def validar_resultado(resultado: dict) -> None:

    unidades = resultado.get("unidades")

    if not isinstance(unidades, list):
        raise ValueError("Lista de unidades inválida.")

    if len(unidades) != len(UNIDADES_OFICIAIS):
        raise ValueError("Quantidade inesperada de unidades.")

    nomes = [item.get("unidade") for item in unidades]

    if len(set(nomes)) != len(nomes):
        raise ValueError("Foram encontradas unidades duplicadas.")

    total_disponiveis = sum(
        item["status_mpox"] == "DISPONÍVEL"
        for item in unidades
    )

    total_indisponiveis = sum(
        item["status_mpox"] == "INDISPONÍVEL"
        for item in unidades
    )

    total_nao_ofertadas = sum(
        item["status_mpox"] == "NÃO OFERTADA"
        for item in unidades
    )

    if total_disponiveis != resultado["total_disponiveis"]:
        raise ValueError("Inconsistência no total disponível.")

    if total_indisponiveis != resultado["total_indisponiveis"]:
        raise ValueError("Inconsistência no total indisponível.")

    if total_nao_ofertadas != resultado["total_nao_ofertadas"]:
        raise ValueError("Inconsistência no total não ofertado.")


# ============================================================
# GERAÇÃO DO JSON PÚBLICO
# ============================================================

def gerar_dados_publicos(resultado: dict) -> dict:

    unidades_publicas = []

    for unidade in resultado["unidades"]:

        unidades_publicas.append({
            "zona": unidade["zona"],
            "unidade": unidade["unidade"],
            "endereco": unidade.get("endereco"),
            "distrito": unidade.get("distrito"),
            "indice_fila": unidade.get("indice_fila"),
            "status_mpox": unidade["status_mpox"],
            "classificacao_provisoria": unidade[
                "classificacao_provisoria"
            ],
            "ultima_informacao": unidade.get("ultima_informacao"),
        })

    return {
        "projeto": "Monitor Mpox São Paulo",
        "versao_dados": 1,
        "fonte": API_URL,
        "inicio_consulta": resultado["inicio_consulta"],
        "fim_consulta": resultado["fim_consulta"],
        "total_unidades_referencia": resultado[
            "total_unidades_referencia"
        ],
        "total_localizadas_api": resultado["total_localizadas"],
        "total_com_informacao_mpox": resultado[
            "total_com_informacao_mpox"
        ],
        "total_disponiveis": resultado["total_disponiveis"],
        "total_indisponiveis": resultado["total_indisponiveis"],
        "total_nao_ofertadas": resultado["total_nao_ofertadas"],
        "total_sem_informacao": resultado["total_sem_informacao"],
        "total_nao_localizadas": resultado["total_nao_localizadas"],
        "classificacao_status": "PROVISÓRIA",
        "aviso": (
            "As classificações de disponibilidade são interpretações "
            "provisórias dos códigos retornados pela API. Confirme "
            "diretamente com a unidade antes de se deslocar."
        ),
        "unidades": unidades_publicas,
    }


# ============================================================
# GRAVAÇÃO SEGURA
# ============================================================

def salvar_json_seguro(caminho: Path, dados: dict) -> None:

    caminho.parent.mkdir(parents=True, exist_ok=True)

    temporario = caminho.with_suffix(caminho.suffix + ".tmp")

    conteudo = json.dumps(
        dados,
        ensure_ascii=False,
        indent=2,
    )

    temporario.write_text(
        conteudo,
        encoding="utf-8",
    )

    # Substituição atômica: preserva o arquivo anterior
    # se a gravação falhar antes da substituição.
    temporario.replace(caminho)


# ============================================================
# COLETA PRINCIPAL
# ============================================================

def coletar() -> dict:

    inicio = agora_sp().isoformat(timespec="seconds")

    print("[INFO] Consultando API da Prefeitura...")

    dados_api = consultar_api()

    print(f"[INFO] Registros recebidos: {len(dados_api)}")

    registros = []

    for cadastro in UNIDADES_OFICIAIS:

        correspondencias = [
            item
            for item in dados_api
            if localizar_unidade(item, cadastro)
        ]

        if not correspondencias:

            registros.append({
                "zona": cadastro["zona"],
                "unidade": cadastro["nome"],
                "nome_cadastro_api": None,
                "id_api": None,
                "endereco": None,
                "cnes": None,
                "distrito": None,
                "coordenadoria": None,
                "indice_fila": None,
                "status_mpox": "NÃO LOCALIZADA NA API",
                "codigo_disponibilidade": None,
                "classificacao_provisoria": False,
                "vacina": None,
                "ultima_informacao": None,
                "consultado_em": inicio,
                "origem": "API De Olho na Fila",
                "aviso_duplicidade": None,
            })

            continue

        unidade = correspondencias[0]

        mpox = extrair_mpox(unidade)

        registro = {
            "zona": cadastro["zona"],
            "unidade": cadastro["nome"],
            "nome_cadastro_api": unidade.get("unidade"),
            "id_api": unidade.get("id"),
            "endereco": unidade.get("endereco"),
            "cnes": unidade.get("cnes"),
            "distrito": unidade.get("distrito"),
            "coordenadoria": unidade.get("coordenadoria"),
            "indice_fila": unidade.get("indice_fila"),
            "status_mpox": mpox["status_mpox"],
            "codigo_disponibilidade": mpox[
                "codigo_disponibilidade"
            ],
            "classificacao_provisoria": mpox[
                "classificacao_provisoria"
            ],
            "vacina": mpox["vacina"],
            "ultima_informacao": unidade.get("last_info"),
            "consultado_em": inicio,
            "origem": "API De Olho na Fila",
            "aviso_duplicidade": (
                f"{len(correspondencias)} registros encontrados."
                if len(correspondencias) > 1
                else None
            ),
        }

        registros.append(registro)

        print(
            f"[OK] {cadastro['nome']}: "
            f"{registro['status_mpox']}"
        )

    fim = agora_sp().isoformat(timespec="seconds")

    total_localizadas = sum(
        item["status_mpox"] != "NÃO LOCALIZADA NA API"
        for item in registros
    )

    total_com_informacao = sum(
        item["vacina"] is not None
        for item in registros
    )

    resultado = {
        "fonte": API_URL,
        "inicio_consulta": inicio,
        "fim_consulta": fim,
        "total_unidades_api": len(dados_api),
        "total_unidades_referencia": len(UNIDADES_OFICIAIS),
        "total_localizadas": total_localizadas,
        "total_com_informacao_mpox": total_com_informacao,
        "total_disponiveis": sum(
            item["status_mpox"] == "DISPONÍVEL"
            for item in registros
        ),
        "total_indisponiveis": sum(
            item["status_mpox"] == "INDISPONÍVEL"
            for item in registros
        ),
        "total_nao_ofertadas": sum(
            item["status_mpox"] == "NÃO OFERTADA"
            for item in registros
        ),
        "total_sem_informacao": sum(
            item["status_mpox"] == "SEM INFORMAÇÃO"
            for item in registros
        ),
        "total_nao_localizadas": sum(
            item["status_mpox"] == "NÃO LOCALIZADA NA API"
            for item in registros
        ),
        "unidades": registros,
        "codigos_status_provisorios": STATUS_DISPONIBILIDADE,
        "observacao": (
            "A disponibilidade é extraída exclusivamente do campo "
            "do imunizante Mpox. A situação da fila não determina "
            "a disponibilidade. Os códigos ainda precisam de "
            "validação documental junto à Prefeitura."
        ),
        "falha_geral": False,
    }

    validar_resultado(resultado)

    dados_publicos = gerar_dados_publicos(resultado)

    # Só grava depois de concluir todas as validações.
    salvar_json_seguro(INTERNAL_FILE, resultado)
    salvar_json_seguro(PUBLIC_FILE, dados_publicos)

    print("\n[FINALIZADO]")
    print(f"Unidades de referência: {len(registros)}")
    print(f"Localizadas na API: {total_localizadas}")
    print(f"Com informação Mpox: {total_com_informacao}")
    print(f"Disponíveis (provisório): {resultado['total_disponiveis']}")
    print(f"Indisponíveis (provisório): {resultado['total_indisponiveis']}")
    print(f"Não ofertadas (provisório): {resultado['total_nao_ofertadas']}")
    print(f"Não localizadas: {resultado['total_nao_localizadas']}")
    print(f"Arquivo público: {PUBLIC_FILE}")

    return resultado


if __name__ == "__main__":

    try:
        coletar()

    except Exception as erro:
        print(
            f"[FALHA] {type(erro).__name__}: {erro}"
        )

        raise
