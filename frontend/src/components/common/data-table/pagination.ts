// Page numbers are one-based. Both DOM slices and the displayed range end at 'end'.
export function pageRange(requested: number, size: number, total: number) {
  const pageSize = Number.isSafeInteger(size) && size > 0 ? size : 1;
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const page = Number.isSafeInteger(requested) ? Math.max(1, Math.min(requested, pages)) : 1;
  const offset = (page - 1) * pageSize;
  return { page, pageSize, pages, offset, end: Math.min(total, offset + pageSize) };
}

export function pageNumbers(cur: number, total: number): (number | "…")[] {
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1);
  if (cur <= 4) return [1, 2, 3, 4, 5, "…", total];
  if (cur >= total - 3) return [1, "…", total - 4, total - 3, total - 2, total - 1, total];
  return [1, "…", cur - 1, cur, cur + 1, "…", total];
}
