import { createContext, useContext, useEffect, useState } from "react";
import { apiFetch, responseError, setUnauthenticatedHandler } from "./api";

export type AuthUser = {
  username: string;
  role: "admin" | "viewer";
  is_active: boolean;
  created_at: string;
};

type AuthContextValue = {
  token: string | null;
  user: AuthUser | null;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

function isTokenResponse(value: unknown): value is { access_token: string } {
  return (
    typeof value === "object" && value !== null &&
    "access_token" in value && typeof value.access_token === "string"
  );
}

function isAuthUser(value: unknown): value is AuthUser {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const record = value as Record<string, unknown>;
  return (
    typeof record.username === "string" &&
    (record.role === "admin" || record.role === "viewer") &&
    typeof record.is_active === "boolean" &&
    typeof record.created_at === "string"
  );
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);

  useEffect(() => {
    const clearSession = () => {
      setToken(null);
      setUser(null);
    };
    setUnauthenticatedHandler(clearSession);
    return () => setUnauthenticatedHandler(null);
  }, []);

  async function login(username: string, password: string) {
    const response = await apiFetch("/auth/login", null, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    if (!response.ok) {
      throw new Error(await responseError(response));
    }
    const tokenBody: unknown = await response.json();
    if (!isTokenResponse(tokenBody)) {
      throw new Error("The authentication service returned an unexpected response.");
    }

    const profileResponse = await apiFetch("/auth/me", tokenBody.access_token);
    if (!profileResponse.ok) {
      throw new Error(await responseError(profileResponse));
    }
    const profile: unknown = await profileResponse.json();
    if (!isAuthUser(profile)) {
      throw new Error("The profile service returned an unexpected response.");
    }
    setToken(tokenBody.access_token);
    setUser(profile);
  }

  function logout() {
    setToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ token, user, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) {
    throw new Error("useAuth must be used within AuthProvider.");
  }
  return value;
}