import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import api, { setLoggedOutHandler, tokens } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(Boolean(tokens.refresh));

  const logout = useCallback(() => {
    tokens.clear();
    setUser(null);
  }, []);

  useEffect(() => {
    setLoggedOutHandler(logout);
    if (!tokens.refresh) return;
    api
      .get("/auth/me/")
      .then((res) => setUser(res.data))
      .catch(() => logout())
      .finally(() => setChecking(false));
  }, [logout]);

  const login = useCallback(async (email, password) => {
    const res = await api.post("/auth/login/", { email, password });
    tokens.save(res.data);
    setUser(res.data.user);
    return res.data.user;
  }, []);

  const register = useCallback(async (display_name, email, password) => {
    const res = await api.post("/auth/register/", { display_name, email, password });
    tokens.save(res.data);
    setUser(res.data.user);
    return res.data.user;
  }, []);

  const value = useMemo(() => ({ user, checking, login, register, logout }), [user, checking, login, register, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
