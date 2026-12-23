import api from "../api/client";

/**
 * The drafts below this one in my list, in the order the seller sees them: [ids]. They are opened one after another
 * (docs/spiral/turn-3.md, R35). The server gives 28 at a time.
 */
export async function draftsAfter(id, ordering = "newest") {
  const get = (page) =>
    api.get("/listings/", { params: { library: "SELL", status: "DRAFT", ordering, page } }).then((res) => res.data);
  const first = await get(1);
  const more = Math.ceil(first.count / 28) - 1;
  const rest = await Promise.all(Array.from({ length: Math.max(0, more) }, (_, i) => get(i + 2)));
  const ids = [first, ...rest].flatMap((page) => page.results.map((book) => book.id));
  return ids.slice(ids.indexOf(Number(id)) + 1);
}
