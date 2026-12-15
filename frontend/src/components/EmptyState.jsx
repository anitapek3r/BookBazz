import Mascot from "./Mascot";

export default function EmptyState({ title, children }) {
  return (
    <div className="empty">
      <Mascot size={120} pose="hiding" />
      <h2>{title}</h2>
      {children}
    </div>
  );
}
