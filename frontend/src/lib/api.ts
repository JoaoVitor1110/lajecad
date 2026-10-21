const CHAVE_TOKEN = "lajecad.token";

export function lerToken(): string | null {
  try {
    return localStorage.getItem(CHAVE_TOKEN);
  } catch {
    return null;
  }
}

export function salvarToken(token: string | null) {
  try {
    if (token) localStorage.setItem(CHAVE_TOKEN, token);
    else localStorage.removeItem(CHAVE_TOKEN);
  } catch {
    /* navegador sem armazenamento: a sessão dura até fechar a aba */
  }
}

export class ErroApi extends Error {
  constructor(public status: number, mensagem: string) {
    super(mensagem);
  }
}

async function requisicao<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  const token = lerToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let body: BodyInit | undefined;
  if (corpo instanceof FormData) body = corpo;
  else if (corpo !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(corpo);
  }
  const resp = await fetch(caminho, { method: metodo, headers, body });
  if (resp.status === 401 && token && !caminho.endsWith("/login")) {
    salvarToken(null);
    window.location.assign("/login");
  }
  if (!resp.ok) {
    let mensagem = `Erro ${resp.status}`;
    try {
      const dados = await resp.json();
      if (typeof dados.detail === "string") mensagem = dados.detail;
    } catch {
      /* resposta sem JSON */
    }
    throw new ErroApi(resp.status, mensagem);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  get: <T>(c: string) => requisicao<T>("GET", c),
  post: <T>(c: string, corpo?: unknown) => requisicao<T>("POST", c, corpo),
  put: <T>(c: string, corpo?: unknown) => requisicao<T>("PUT", c, corpo),
  patch: <T>(c: string, corpo?: unknown) => requisicao<T>("PATCH", c, corpo),
  del: <T>(c: string) => requisicao<T>("DELETE", c),
};
