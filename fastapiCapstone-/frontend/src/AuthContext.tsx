import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { fetchProfile, login, type ApiSession } from "./services/api";
import type { UserProfile } from "./types";

interface AuthContextValue {
  user: UserProfile | null;
  session: ApiSession | null;
  sessionMessage: string;
  signIn: (username: string, password: string) => Promise<void>;
  signOut: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [authenticated, setAuthenticated] = useState<{ user: UserProfile; session: ApiSession } | null>(null);
  const [sessionMessage, setSessionMessage] = useState("");
  const currentController = useRef<AbortController | null>(null);

  useEffect(() => () => {
    currentController.current?.abort();
    currentController.current = null;
  }, []);

  function signOut() {
    currentController.current?.abort();
    currentController.current = null;
    setAuthenticated(null);
    setSessionMessage("");
  }

  async function signIn(username: string, password: string) {
    currentController.current?.abort();
    const controller = new AbortController();
    currentController.current = controller;
    setSessionMessage("");
    try {
      const token = await login(username.trim(), password, controller.signal);
      if (token.token_type !== "bearer" || !token.access_token) throw new Error("Invalid response");
      const session: ApiSession = {
        token: token.access_token,
        signal: controller.signal,
        onUnauthorized: () => {
          if (currentController.current !== controller) return;
          controller.abort();
          currentController.current = null;
          setAuthenticated(null);
          setSessionMessage("Your session has ended. Please sign in again.");
        },
      };
      const user = await fetchProfile(session);
      if (!user.is_active || (user.role !== "admin" && user.role !== "viewer")) throw new Error("Invalid profile");
      if (controller.signal.aborted || currentController.current !== controller) return;
      setAuthenticated({ user, session });
    } catch (error) {
      if (currentController.current === controller) {
        currentController.current = null;
        controller.abort();
      }
      throw error;
    }
  }

  return (
    <AuthContext.Provider value={{
      user: authenticated?.user ?? null,
      session: authenticated?.session ?? null,
      sessionMessage,
      signIn,
      signOut,
    }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}