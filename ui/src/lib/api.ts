import { API_BASE_URL } from "@/lib/config";

type FastApiError = {
  detail?: unknown;
};

async function readErrorMessage(res: Response): Promise<string> {
  let payload: unknown = null;
  try {
    payload = (await res.json()) as unknown;
  } catch {
    try {
      payload = await res.text();
    } catch {
      payload = null;
    }
  }

  if (payload && typeof payload === "object" && "detail" in payload) {
    const detail = (payload as FastApiError).detail;
    if (typeof detail === "string" && detail.trim()) return detail;
    return JSON.stringify(detail);
  }

  if (typeof payload === "string" && payload.trim()) return payload;
  return `Request failed (HTTP ${res.status})`;
}

export async function apiPost<TResponse>(
  path: string,
  body: unknown,
): Promise<TResponse> {
  const url = `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!res.ok) {
    const message = await readErrorMessage(res);
    throw new Error(message);
  }

  return (await res.json()) as TResponse;
}

