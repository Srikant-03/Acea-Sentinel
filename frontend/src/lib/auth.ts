/**
 * Auth utilities — shared across all frontend API calls.
 * Centralized token management + authenticated fetch wrapper.
 */

const API_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000"

/** Get stored JWT token */
export function getToken(): string | null {
  if (typeof window === "undefined") return null
  return localStorage.getItem("acea_token")
}

/** Get stored user info */
export function getUser(): { username: string; role: string } | null {
  if (typeof window === "undefined") return null
  try {
    const raw = localStorage.getItem("acea_user")
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

/** Clear auth state and redirect to login */
export function logout() {
  localStorage.removeItem("acea_token")
  localStorage.removeItem("acea_user")
  window.location.href = "/"
}

/** Check if user is authenticated */
export function isAuthenticated(): boolean {
  return !!getToken()
}

/**
 * Authenticated fetch wrapper.
 * Automatically injects Bearer token.
 * Redirects to login on 401.
 */
export async function authFetch(
  path: string,
  options: RequestInit = {}
): Promise<Response> {
  const token = getToken()
  
  const headers = new Headers(options.headers || {})
  if (token) {
    headers.set("Authorization", `Bearer ${token}`)
  }
  
  const url = path.startsWith("http") ? path : `${API_URL}${path}`
  
  const res = await fetch(url, {
    ...options,
    headers,
  })
  
  // Auto-logout on 401
  if (res.status === 401) {
    logout()
  }
  
  return res
}
