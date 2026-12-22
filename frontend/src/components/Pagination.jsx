import Icon from "./Icon";
import { translate as t } from "../i18n";

/**
 * Which page numbers to show: always the first and last, and the pages next to the current one, with "…" for the gaps.
 * 1 [2] 3 4 5 … 10   ·   1 … 5 [6] 7 … 10   ·   1 … 6 7 8 9 [10]   (the same number of buttons on every page)
 */
export function pageItems(page, pages, windowSize = 3) {
  if (pages <= windowSize + 4) return Array.from({ length: pages }, (_, i) => i + 1);
  const half = Math.floor(windowSize / 2);
  let start = page - half;
  let end = page + half;
  if (start <= 3) [start, end] = [2, windowSize + 2]; // near the start: 1 2 3 4 5 … last
  if (end >= pages - 2) [start, end] = [pages - windowSize - 1, pages - 1]; // near the end
  const items = [1];
  if (start > 2) items.push("gap-start");
  for (let p = start; p <= end; p += 1) items.push(p);
  if (end < pages - 1) items.push("gap-end");
  items.push(pages);
  return items;
}

/**
 * ‹ page numbers ›  in one bar. Shown whenever there is something to page through (even a single page, with the
 * arrows disabled), so people always see where the next page would be.
 */
export default function Pagination({ page, count, pageSize = 28, onChange }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (!count) return null;
  return (
    <nav className="pagination" aria-label={t("Pages")}>
      <button
        type="button"
        className="page-edge"
        disabled={page <= 1}
        aria-label={t("Previous")}
        onClick={() => onChange(page - 1)}
      >
        <Icon name="chevron-back" size={18} className="arrow" />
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
      <button
        type="button"
        className="page-edge"
        disabled={page >= pages}
        aria-label={t("Next")}
        onClick={() => onChange(page + 1)}
      >
        <Icon name="chevron-next" size={18} className="arrow" />
      </button>
    </nav>
  );
}
