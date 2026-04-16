/**
 * Auth utilities — shared across all frontend API calls.
 * Uses Auth.js session cookies (httpOnly) instead of localStorage tokens.
 */

const API_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000"

/**
 * Authenticated fetch wrapper.
 * Sends Auth.js session cookie to FastAPI and redirects on 401.
 */
export async function authFetch(
  path: string,
  options: RequestInit = {}
): Promise<Response> {
  const headers = new Headers(options.headers || {})

  const url = path.startsWith("http") ? path : `${API_URL}${path}`

  const res = await fetch(url, {
    ...options,
    headers,
    credentials: "include",
  })

  if (res.status === 401 && typeof window !== "undefined") {
    window.location.href = "/"
  }

  return res
}
