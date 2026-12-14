import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useRealtimeState } from "../realtime/RealtimeContext";
import Wordmark from "./Wordmark";

export default function Layout() {
  const { user, logout } = useAuth();
  const { unread } = useRealtimeState();
  return (
    <>
      <a className="visually-hidden" href="#main">
        Skip to content
      </a>
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/market" className="logo" aria-label="BookBazz home">
            <Wordmark placement="end" />
          </Link>
          <nav className="nav" aria-label="Main">
            <NavLink to="/market">Market</NavLink>
            <NavLink to="/messages">
              Messages
              {unread > 0 && (
                <span className="badge" aria-label={`${unread} unread`}>
                  {unread > 99 ? "99+" : unread}
                </span>
              )}
            </NavLink>
            <NavLink to="/profile" title={user?.display_name}>
              Profile
            </NavLink>
            <button type="button" className="btn btn-ghost btn-small nav-logout" onClick={logout}>
              Log out
            </button>
          </nav>
        </div>
      </header>
      <main id="main">
        <Outlet />
      </main>
    </>
  );
}
