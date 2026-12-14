import EmptyState from "../components/EmptyState";

/** Temporary page for sections built in the next parts of Step 9. */
export default function ComingSoon({ what, part }) {
  return (
    <div className="page">
      <EmptyState title={`${what} — coming in part ${part}`}>
        <p className="muted">The backend for this is ready; the page is being built next.</p>
      </EmptyState>
    </div>
  );
}
