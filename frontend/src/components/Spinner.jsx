export default function Spinner({ label = "Loading" }) {
  return (
    <div role="status">
      <div className="spinner" />
      <span className="visually-hidden">{label}</span>
    </div>
  );
}
