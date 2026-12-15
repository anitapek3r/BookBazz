import { formatPrice } from "../lib/labels";
import Spinner from "./Spinner";

/** The five dashboard numbers (GET /api/profile/stats/ or /insights/). */
export default function StatsBar({ stats }) {
  const items = stats
    ? [
        ["Money earned", formatPrice(stats.money_earned)],
        ["Money spent", formatPrice(stats.money_spent)],
        ["Books sold", stats.books_sold],
        ["Books bought", stats.books_bought],
        ["Favorite genre", stats.top_genre || "—"],
      ]
    : [];
  return (
    <section className="stats panel" aria-label="Your stats">
      {!stats ? (
        <Spinner />
      ) : (
        <dl>
          {items.map(([label, value]) => (
            <div key={label} className="stat">
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
