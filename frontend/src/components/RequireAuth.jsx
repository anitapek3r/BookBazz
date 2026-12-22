import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import Spinner from "./Spinner";

/** Pages behind login. Not logged in → landing page, then back here after login. */
export default function RequireAuth({ children }) {
  const { user, checking } = useAuth();
  const location = useLocation();
  if (checking) return <Spinner />;
  if (!user) return <Navigate to="/" replace state={{ from: location.pathname + location.search }} />;
  return children ?? <Outlet />;
}
