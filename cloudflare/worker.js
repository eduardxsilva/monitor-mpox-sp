// Monitor Mpox SP — proxy HTTPS mínimo (Cloudflare Worker, plano gratuito)
// Cole este arquivo inteiro no editor do painel da Cloudflare.
// Nenhum segredo no código: a chave, se usada, vem de env.PROXY_KEY.

const API_URL = "https://deolhonafila-api.smsprefeiturasp.com.br/api/dados";
const MIN_REGISTROS = 100;
const CACHE_URL = "https://monitor-mpox-sp-cache.local/dados";
const CACHE_FRESCO_SEGUNDOS = 900; // 15 min
const CACHE_MAXIMO_SEGUNDOS = 21600; // 6 h, so em falha da API

function json(resposta, status = 200) {
  return new Response(JSON.stringify(resposta), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8" },
  });
}

function ehTimeout(erro) {
  return erro && (erro.name === "TimeoutError" || erro.name === "AbortError");
}

async function buscarApi(timeoutMs) {
  const inicio = Date.now();
  const resposta = await fetch(API_URL, {
    method: "GET",
    headers: {
      Accept: "application/json",
      "User-Agent": "MonitorMpoxSP-Proxy/1.0",
    },
    signal: AbortSignal.timeout(timeoutMs),
  });
  const texto = await resposta.text();
  return { resposta, texto, tempoMs: Date.now() - inicio };
}

async function diagnostico(request) {
  const inicio = Date.now();
  const base = {
    sucesso: false,
    status_http: null,
    tempo_ms: null,
    tamanho_bytes: null,
    content_type: null,
    eh_json_array: false,
    total_registros: null,
    colo_cloudflare: request.cf?.colo ?? null,
    pais_cloudflare: request.cf?.country ?? null,
    erro: null,
  };

  try {
    const { resposta, texto, tempoMs } = await buscarApi(10000);
    base.status_http = resposta.status;
    base.tempo_ms = tempoMs;
    base.tamanho_bytes = new TextEncoder().encode(texto).length;
    base.content_type = resposta.headers.get("content-type");

    let dados = null;
    try {
      dados = JSON.parse(texto);
    } catch {
      dados = null;
    }
    base.eh_json_array = Array.isArray(dados);
    base.total_registros = base.eh_json_array ? dados.length : null;
    base.sucesso =
      resposta.status === 200 && base.eh_json_array && dados.length >= MIN_REGISTROS;
    if (!base.sucesso && !base.erro) {
      base.erro =
        resposta.status !== 200
          ? `API respondeu HTTP ${resposta.status}`
          : !base.eh_json_array
            ? "Resposta não é um array JSON"
            : `Array com apenas ${dados.length} registros (mínimo ${MIN_REGISTROS})`;
    }
  } catch (erro) {
    base.tempo_ms = Date.now() - inicio;
    base.erro = `${erro.name}: ${erro.message}`;
  }

  return json(base, 200);
}

async function dados(request, env, ctx) {
  if (env.PROXY_KEY) {
    const chave = request.headers.get("X-API-Key");
    if (!chave || chave !== env.PROXY_KEY) {
      return json({ erro: "Não autorizado: header X-API-Key ausente ou incorreto." }, 401);
    }
  }

  // O Worker roda no colo mais perto de quem chama: chamada do Brasil cai
  // em GRU e a API aceita; chamada do Streamlit (EUA) cai em colo americano
  // e a API nao responde. Cache transparente resolve: serve a ultima
  // resposta boa, sempre com consultado_em original visivel.
  // KV e global entre colos; Cache API e por colo e nao resolveria.
  let cacheAntigo = null;
  if (env.DADOS_KV) {
    cacheAntigo = await env.DADOS_KV.get("dados", "json").catch(() => null);
    const idade = cacheAntigo
      ? (Date.now() - Date.parse(cacheAntigo.consultado_em)) / 1000
      : Infinity;
    if (idade < CACHE_FRESCO_SEGUNDOS) {
      return json({ ...cacheAntigo, cache: true, idade_cache_segundos: Math.round(idade) });
    }
  }

  try {
    const { resposta, texto } = await buscarApi(15000);

    if (resposta.status !== 200) {
      return json(
        { erro: `API da Prefeitura respondeu HTTP ${resposta.status}.` },
        502
      );
    }

    let registros;
    try {
      registros = JSON.parse(texto);
    } catch {
      return json({ erro: "API da Prefeitura retornou JSON inválido." }, 502);
    }

    if (!Array.isArray(registros) || registros.length < MIN_REGISTROS) {
      return json(
        {
          erro: `Resposta inválida da API: esperado array com pelo menos ${MIN_REGISTROS} registros.`,
          total_registros: Array.isArray(registros) ? registros.length : null,
        },
        502
      );
    }

    const corpo = {
      fonte: API_URL,
      consultado_em: new Date().toISOString(),
      total_registros: registros.length,
      dados: registros,
    };
    if (env.DADOS_KV) {
      ctx.waitUntil(
        env.DADOS_KV.put("dados", JSON.stringify(corpo), {
          expirationTtl: CACHE_MAXIMO_SEGUNDOS,
        })
      );
    }
    return json(corpo);
  } catch (erro) {
    if (cacheAntigo) {
      const idade = (Date.now() - Date.parse(cacheAntigo.consultado_em)) / 1000;
      if (idade < CACHE_MAXIMO_SEGUNDOS) {
        return json({
          ...cacheAntigo,
          cache: true,
          idade_cache_segundos: Math.round(idade),
          aviso: "API nao respondeu nesta chamada; servindo ultima resposta boa.",
        });
      }
    }
    if (ehTimeout(erro)) {
      return json(
        { erro: "Timeout ao consultar a API da Prefeitura.", detalhe: `${erro.name}: ${erro.message}` },
        504
      );
    }
    return json(
      { erro: "Falha ao consultar a API da Prefeitura.", detalhe: `${erro.name}: ${erro.message}` },
      502
    );
  }
}


// ---------------------------------------------------------- alertas e-mail
// Cadastro: POST /alertas {"email": "..."} grava no KV (alertas:emails).
// Cron (scheduled): confere a API; para cada unidade DISPONIVEL, envia
// no maximo UM e-mail por dia por pessoa por unidade. O registro
// enviado:{data}:{email}:{unidade} no KV (TTL 2 dias) e a trava
// anti-duplicidade. Envio via Resend, chave no secret RESEND_API_KEY
// e remetente em env.EMAIL_REMETENTE. Sem a chave, nada e enviado.

const EMAIL_RE = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/;

async function cadastrarAlerta(request, env) {
  let corpo;
  try { corpo = await request.json(); } catch {
    return json({ erro: "JSON inválido." }, 400);
  }
  const email = String(corpo.email || "").trim().toLowerCase();
  if (email.length > 254 || !EMAIL_RE.test(email)) {
    return json({ erro: "E-mail inválido." }, 400);
  }
  if (!env.DADOS_KV) return json({ erro: "KV não configurado." }, 503);
  const lista = (await env.DADOS_KV.get("alertas:emails", "json")) || [];
  if (!lista.includes(email)) {
    if (lista.length >= 10000) return json({ erro: "Limite de cadastros." }, 429);
    lista.push(email);
    await env.DADOS_KV.put("alertas:emails", JSON.stringify(lista));
  }
  return json({ ok: true, mensagem: "Cadastro registrado." });
}

function unidadesDisponiveis(registros) {
  const achadas = [];
  for (const item of registros) {
    let vacinas = item.vacinas || {};
    if (typeof vacinas === "string") {
      try { vacinas = JSON.parse(vacinas); } catch { vacinas = {}; }
    }
    const lista = Array.isArray(vacinas) ? vacinas : Object.values(vacinas);
    for (const v of lista) {
      if (!v || typeof v !== "object") continue;
      const nome = String(v.vacina || v.nome || "");
      const codigo = v.disponibilidade;
      if (/mpox/i.test(nome) && Number(codigo) === 1) {
        achadas.push(String(item.unidade || item.nome || "Unidade"));
      }
    }
  }
  return [...new Set(achadas)];
}

async function enviarEmail(env, para, unidade, data) {
  const resposta = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.RESEND_API_KEY}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      from: env.EMAIL_REMETENTE || "Monitor Mpox SP <onboarding@resend.dev>",
      to: [para],
      subject: `Vacina Mpox disponível: ${unidade}`,
      text:
        `Olá!\n\nA unidade ${unidade} informou disponibilidade da ` +
        `vacina contra mpox em ${data}.\n\nConfirme com a unidade ` +
        `antes de se deslocar, pois a disponibilidade pode mudar.\n\n` +
        `Monitor Mpox SP\nhttps://monitor-mpox-sp.streamlit.app/`,
    }),
  });
  return resposta.ok;
}

async function verificarAlertas(env) {
  if (!env.DADOS_KV || !env.RESEND_API_KEY) return;
  const emails = (await env.DADOS_KV.get("alertas:emails", "json")) || [];
  if (!emails.length) return;
  let registros;
  try {
    const { resposta, texto } = await buscarApi(15000);
    if (resposta.status !== 200) return;
    registros = JSON.parse(texto);
  } catch { return; }
  if (!Array.isArray(registros)) return;

  const hoje = new Date().toLocaleDateString("en-CA", {
    timeZone: "America/Sao_Paulo",
  });
  for (const unidade of unidadesDisponiveis(registros)) {
    for (const email of emails) {
      const chave = `enviado:${hoje}:${email}:${unidade}`;
      if (await env.DADOS_KV.get(chave)) continue; // ja avisado hoje
      if (await enviarEmail(env, email, unidade, hoje)) {
        await env.DADOS_KV.put(chave, "1", { expirationTtl: 172800 });
      }
    }
  }
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    if (url.pathname === "/alertas" && request.method === "POST") {
      return cadastrarAlerta(request, env);
    }
    if (request.method !== "GET") {
      return json({ erro: "Método não permitido." }, 405);
    }

    switch (url.pathname) {
      case "/health":
        return json({
          ok: true,
          servico: "monitor-mpox-sp-proxy",
          timestamp: new Date().toISOString(),
        });
      case "/diagnostico":
        return diagnostico(request);
      case "/dados":
        return dados(request, env, ctx);
      default:
        return json({ erro: "Rota não encontrada.", rotas: ["/health", "/diagnostico", "/dados", "/alertas"] }, 404);
    }
  },
  async scheduled(evento, env, ctx) {
    ctx.waitUntil(verificarAlertas(env));
  },
};
