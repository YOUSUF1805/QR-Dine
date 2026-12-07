export const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { token?: string; sessionToken?: string } = {}
): Promise<T> {
  const { token, sessionToken, headers, ...rest } = options;
  const mergedHeaders: Record<string, string> = {
    "Content-Type": "application/json",
    ...(headers as Record<string, string>),
  };
  if (token) mergedHeaders["Authorization"] = `Bearer ${token}`;
  if (sessionToken) mergedHeaders["X-Session-Token"] = sessionToken;

  const res = await fetch(apiUrl(path), {
    ...rest,
    headers: mergedHeaders,
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      msg = body.detail || msg;
    } catch {
      // ignore json parse errors
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export function connectWs(
  channel: string,
  onEvent: (event: string, data: any) => void
): () => void {
  const wsBase = API_BASE
    ? API_BASE.replace(/^http/i, "ws")
    : `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}`;
  const url = `${wsBase}/ws/${channel}`;
  let ws: WebSocket | null = null;
  let closed = false;
  let timer: number | undefined;

  const connect = () => {
    if (closed) return;
    ws = new WebSocket(url);
    ws.onmessage = (ev) => {
      try {
        const parsed = JSON.parse(ev.data);
        onEvent(parsed.event, parsed.data);
      } catch {
        // ignore invalid frames
      }
    };
    ws.onclose = () => {
      if (!closed) {
        timer = window.setTimeout(connect, 2000);
      }
    };
  };

  connect();
  return () => {
    closed = true;
    if (timer) window.clearTimeout(timer);
    ws?.close();
  };
}
