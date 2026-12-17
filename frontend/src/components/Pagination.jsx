import { translate as t } from "../i18n";

/**
 * Which page numbers to show: always the first and last, and a window of 5 that follows the current page,
 * with "…" for the gaps.  1 [2] 3 4 5 … 10   ·   1 … 4 5 [6] 7 8 … 10   ·   1 … 6 7 8 9 [10]
 */
export function pageItems(page, pages, windowSize = 5) {
  if (pages <= windowSize + 2) return Array.from({ length: pages }, (_, i) => i + 1);
  const half = Math.floor(windowSize / 2);
  let start = Math.max(2, page - half);
  let end = Math.min(pages - 1, page + half);
  if (page - half < 2) end = Math.min(pages - 1, windowSize); // near the start: 1 2 3 4 5 … last
  if (page + half > pages - 1) start = Math.max(2, pages - windowSize + 1); // near the end
  const items = [1];
  if (start > 2) items.push("gap-start");
  for (let p = start; p <= end; p += 1) items.push(p);
  if (end < pages - 1) items.push("gap-end");
  items.push(pages);
  return items;
}

/**
 * ← Previous · page numbers · Next →. Shown whenever there is something to page through (even a single page,
 * with the arrows disabled), so people always see where the next page would be.
 */
export default function Pagination({ page, count, pageSize = 30, onChange }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (!count) return null;
  return (
    <nav className="pagination" aria-label={t("Pages")}>
      <button type="button" className="btn btn-small" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        <span className="arrow" aria-hidden="true">
          ←
        </span>{" "}
        {t("Previous")}
      </button>
      <ol className="page-numbers">
        {pageItems(page, pages).map((item) =>
          typeof item === "number" ? (
            <li key={item}>
              <button
                type="button"
                className={`page-number ${item === page ? "is-current" : ""}`}
                aria-current={item === page ? "page" : undefined}
                aria-label={t("Page {page}", { page: item })}
                onClick={() => item !== page && onChange(item)}
              >
                {item}
              </button>
            </li>
          ) : (
            <li key={item} className="page-gap" aria-hidden="true">
              …
            </li>
          ),
        )}
      </ol>
      <button type="button" className="btn btn-small" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        {t("Next")}{" "}
        <span className="arrow" aria-hidden="true">
          →
        </span>
      </button>
    </nav>
  );
}
