import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import api, { endSession, replaceTokens, setLoggedOutHandler, tokens } from "../api/client";
import { setMyGender } from "../i18n";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUserState] = useState(null);
  const [checking, setChecking] = useState(Boolean(tokens.refresh));

  // Every change of the user also tells the translations their gender (Hebrew "you" forms), before the re-render.
  const setUser = useCallback((next) => {
    setMyGender(next?.gender);
    setUserState(next);
  }, []);

  /** The session has already ended on the server: forget it here too. */
  const forget = useCallback(() => {
    tokens.clear();
    setUser(null);
  }, [setUser]);

  const logout = useCallback(() => {
    endSession();
    setUser(null);
  }, [setUser]);

  const refreshUser = useCallback(() => api.get("/auth/me/").then((res) => setUser(res.data)), [setUser]);

  useEffect(() => {
    setLoggedOutHandler(forget);
    if (!tokens.refresh) return;
    refreshUser()
      .catch(() => setUser(null)) // an ended session was already forgotten; keep the tokens if the server is down
      .finally(() => setChecking(false));
  }, [forget, refreshUser, setUser]);

  const login = useCallback(
    async (email, password) => {
      const res = await api.post("/auth/login/", { email, password });
      tokens.save(res.data);
      setUser(res.data.user);
      return res.data.user;
    },
    [setUser],
  );

  const register = useCallback(
    async (display_name, email, password, gender, accept_terms) => {
      const res = await api.post("/auth/register/", { display_name, email, password, gender, accept_terms });
      tokens.save(res.data);
      setUser(res.data.user);
      return res.data.user;
    },
    [setUser],
  );

  /** "Try the demo": log in as the demo reader (the server knows which account; no password in this code). */
  const loginDemo = useCallback(async () => {
    const res = await api.post("/auth/demo/");
    tokens.save(res.data);
    setUser(res.data.user);
    return res.data.user;
  }, [setUser]);

  /** Save changes to my account (PATCH /auth/me/), e.g. { gender: "F" }. */
  const updateUser = useCallback(
    async (changes) => {
      const res = await api.patch("/auth/me/", changes);
      setUser(res.data);
      return res.data;
    },
    [setUser],
  );

  const acceptTerms = useCallback(async () => {
    const res = await api.post("/auth/terms/", { accept_terms: true });
    setUser(res.data);
  }, [setUser]);

  /** Other devices are logged out; this one gets new tokens. */
  const changePassword = useCallback(
    async (current_password, password) => {
      const res = await replaceTokens(api.post("/auth/password/change/", { current_password, password }));
      setUser(res.data.user);
    },
    [setUser],
  );

  const value = useMemo(
    () => ({
      user,
      checking,
      login,
      loginDemo,
      register,
      updateUser,
      acceptTerms,
      refreshUser,
      changePassword,
      logout,
      forget,
    }),
    [user, checking, login, loginDemo, register, updateUser, acceptTerms, refreshUser, changePassword, logout, forget],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
