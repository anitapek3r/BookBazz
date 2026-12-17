import { formatPrice, genreLabel } from "../lib/labels";
import Spinner from "./Spinner";
import { translate as t } from "../i18n";

/** The five dashboard numbers (GET /api/profile/stats/ or /insights/). */
export default function StatsBar({ stats }) {
  const items = stats
    ? [
        [t("Money earned"), formatPrice(stats.money_earned)],
        [t("Money spent"), formatPrice(stats.money_spent)],
        [t("Books sold"), stats.books_sold],
        [t("Books bought"), stats.books_bought],
        [t("Favorite genre"), stats.top_genre ? genreLabel(stats.top_genre) : "—"],
      ]
    : [];
  return (
    <section className="stats panel" aria-label={t("Your stats")}>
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
