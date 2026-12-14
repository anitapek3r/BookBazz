import { Link } from "react-router-dom";
import EmptyState from "../components/EmptyState";

export default function NotFound() {
  return (
    <div className="page">
      <EmptyState title="This page isn't on our shelves">
        <p className="muted">The link may be old, or the book was sold.</p>
        <Link to="/market" className="btn btn-primary">
          Back to the Market
        </Link>
      </EmptyState>
    </div>
  );
}
