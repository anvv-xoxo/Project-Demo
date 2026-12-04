const API_PREFIXES = ["/auth", "/devices", "/analytics"];

let unauthenticatedHandler: (() => void) | null = null;

export function setUnauthenticatedHandler(handler: (() => void) | null) {
  unauthenticatedHandler = handler;
}

export async function apiFetch(
  path: string,
  token: string | null,
  init: RequestInit = {},
): Promise<Response> {
  const requestPath = path.split("?", 1)[0];
  if (!API_PREFIXES.some((prefix) => requestPath === prefix || requestPath.startsWith(`${prefix}/`))) {
    throw new Error("Request path is not a configured NetPulse API route.");
  }

  const headers = new Headers(init.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const response = await fetch(path, { ...init, headers });
  if (response.status === 401 && token) {
    unauthenticatedHandler?.();
  }
  return response;
}

export async function responseError(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (typeof body === "object" && body !== null && "detail" in body) {
      const detail = body.detail;
      if (typeof detail === "string") {
        return detail;
      }
      if (Array.isArray(detail)) {
        return detail
          .map((item) => {
            if (typeof item !== "object" || item === null) {
              return "";
            }
            const location: unknown = "loc" in item ? item.loc : undefined;
            const field = Array.isArray(location)
              ? location.filter((part: unknown) => part !== "body").join(".")
              : "";
            const message = "msg" in item && typeof item.msg === "string" ? item.msg : "";
            return field ? `${field}: ${message}` : message;
          })
          .filter(Boolean)
          .join(" ");
      }
    }
  } catch {
    return `The NetPulse service returned HTTP ${response.status}.`;
  }
  return `The NetPulse service returned HTTP ${response.status}.`;
}