import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import api, { isRefused, setLoggedOutHandler, tokens } from "../api/client";
import { setMyGender } from "../i18n";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUserState] = useState(null);
  const [justLoggedIn, setJustLoggedIn] = useState(false); // shows the film about the site (IntroAfterLogin)
  const [checking, setChecking] = useState(Boolean(tokens.refresh));

  // Every change of the user also tells the translations their gender (Hebrew "you" forms), before the re-render.
  const setUser = useCallback((next) => {
    setMyGender(next?.gender);
    setUserState(next);
  }, []);

  const logout = useCallback(() => {
    tokens.clear();
    setJustLoggedIn(false);
    setUser(null);
  }, [setUser]);

  useEffect(() => {
    setLoggedOutHandler(logout);
    if (!tokens.refresh) return;
    api
      .get("/auth/me/")
      .then((res) => setUser(res.data))
      .catch((err) => isRefused(err) && logout()) // the server is down: stay logged in for the next visit
      .finally(() => setChecking(false));
  }, [logout, setUser]);

  /** The answer to a login: keep its tokens. Not on a refresh, when the reader is still logged in. */
  const enter = useCallback(
    (data) => {
      tokens.save(data);
      setJustLoggedIn(true);
      setUser(data.user);
      return data.user;
    },
    [setUser],
  );
  const welcomed = useCallback(() => setJustLoggedIn(false), []);

  const login = useCallback(
    async (email, password) => {
      const res = await api.post("/auth/login/", { email, password });
      return enter(res.data);
    },
    [enter],
  );

  const register = useCallback(
    async (display_name, email, password, gender) => {
      const res = await api.post("/auth/register/", { display_name, email, password, gender });
      return enter(res.data);
    },
    [enter],
  );

  /** "Try the demo": log in as the demo reader (the server knows which account; no password in this code). */
  const loginDemo = useCallback(async () => {
    const res = await api.post("/auth/demo/");
    return enter(res.data);
  }, [enter]);

  /** Save changes to my account (PATCH /auth/me/), e.g. { gender: "F" }. */
  const updateUser = useCallback(
    async (changes) => {
      const res = await api.patch("/auth/me/", changes);
      setUser(res.data);
      return res.data;
    },
    [setUser],
  );

  /**
   * Every other device is logged out; this one goes on with the new tokens in the answer. The server also closes the
   * open chat connections: a new user object makes this page's one start again with the new token (RealtimeContext).
   */
  const changePassword = useCallback(async (current_password, password) => {
    const res = await api.post("/auth/password/change/", { current_password, password });
    tokens.save(res.data);
    setUserState((me) => ({ ...me }));
  }, []);

  const deleteAccount = useCallback(
    async (current_password) => {
      await api.post("/auth/me/delete/", { current_password });
      logout();
    },
    [logout],
  );

  /** Save my profile picture (a photo file), or remove it (null). */
  const savePicture = useCallback(
    async (file) => {
      const body = new FormData();
      if (file) body.append("image", file);
      const res = await (file ? api.put("/auth/me/picture/", body) : api.delete("/auth/me/picture/"));
      setUser(res.data);
    },
    [setUser],
  );

  const value = useMemo(
    () => ({
      user,
      checking,
      justLoggedIn,
      welcomed,
      login,
      loginDemo,
      register,
      updateUser,
      savePicture,
      changePassword,
      deleteAccount,
      logout,
    }),
    [
      user,
      checking,
      justLoggedIn,
      welcomed,
      login,
      loginDemo,
      register,
      updateUser,
      savePicture,
      changePassword,
      deleteAccount,
      logout,
    ],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
