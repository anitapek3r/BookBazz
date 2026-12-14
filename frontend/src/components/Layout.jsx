import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import Wordmark from "./Wordmark";

export default function Layout({ unread = 0 }) {
  const { user, logout } = useAuth();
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
            <button type="button" className="btn btn-ghost btn-small" style={{ color: "var(--cream)" }} onClick={logout}>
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
