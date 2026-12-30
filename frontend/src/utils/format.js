/** Formatting helpers for VND currency, percentages, and safe Markdown display. */

export function fmtVND(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  return Math.round(Number(val)).toLocaleString("vi-VN");
}

export function fmtNum(val, digits = 1) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  return Number(val).toLocaleString("vi-VN", {
    minimumFractionDigits: 0,
    maximumFractionDigits: digits,
  });
}

export function fmtBillion(milVal) {
  if (!milVal && milVal !== 0) return "—";
  return fmtNum(Number(milVal) / 1000, 1);
}

export function fmtPct(val, showSign = true) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  const n = Number(val);
  const sign = showSign && n > 0 ? "+" : "";
  return `${sign}${n.toFixed(2)}%`;
}

export function pnlClass(val) {
  const n = Number(val || 0);
  if (n > 0) return "text-up";
  if (n < 0) return "text-down";
  return "text-muted";
}

export const STATUS_LABELS = {
  holding: { label: "Đang nắm giữ", cls: "badge-green" },
  watching: { label: "Đang theo dõi", cls: "badge-indigo" },
  archived: { label: "Lưu trữ", cls: "badge-muted" },
};

export const STRATEGY_LABELS = {
  long_term: "Dài hạn",
  dca: "Tích sản DCA",
  swing: "Lướt sóng",
  dao_hang: "Đảo hàng",
};

export const NOTE_CATEGORIES = {
  thesis: "Luận điểm",
  bctc: "BCTC",
  news: "Tin tức",
  meeting: "ĐHCĐ / IR",
  note: "Ghi chú",
};
