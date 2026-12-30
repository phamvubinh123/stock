import { useEffect, useState } from "react";
import { Plus, Trash2, BookMarked } from "lucide-react";
import { api } from "../api/client";
import { fmtVND, STRATEGY_LABELS } from "../utils/format";

export default function Journal({ onOpenCompany, onOpenTradeModal, refreshKey }) {
  const [trades, setTrades] = useState([]);
  const [tickerFilter, setTickerFilter] = useState("");
  const [sideFilter, setSideFilter] = useState("");
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    try {
      const params = {};
      if (tickerFilter.trim()) params.ticker = tickerFilter.trim().toUpperCase();
      if (sideFilter) params.side = sideFilter;
      const res = await api.listTrades(params);
      setTrades(res.trades || []);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [sideFilter, refreshKey]);

  async function handleDelete(id) {
    if (!window.confirm("Xóa giao dịch này khỏi nhật ký?")) return;
    await api.deleteTrade(id);
    setTrades((prev) => prev.filter((t) => t.id !== id));
  }

  return (
    <div>
      <div className="card-header" style={{ marginBottom: 18 }}>
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700 }}>Nhật ký Mua / Bán</h1>
          <div style={{ fontSize: 13, color: "var(--text-2)" }}>
            Mọi lệnh giao dịch tự động đồng bộ vào Danh mục, P&L và vẽ điểm lệnh trên Biểu đồ
          </div>
        </div>
        <button className="btn btn-primary" onClick={() => onOpenTradeModal("")}>
          <Plus size={14} /> Ghi lệnh mới
        </button>
      </div>

      <div className="card">
        <div className="card-header" style={{ flexWrap: "wrap" }}>
          <div className="card-title">
            <BookMarked size={16} /> Sổ lệnh ({trades.length})
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <input
              className="input mono"
              style={{ width: 130 }}
              placeholder="Lọc mã (FPT)"
              value={tickerFilter}
              onChange={(e) => setTickerFilter(e.target.value.toUpperCase())}
              onKeyDown={(e) => e.key === "Enter" && load()}
            />
            <select className="select" style={{ width: 140 }} value={sideFilter} onChange={(e) => setSideFilter(e.target.value)}>
              <option value="">Tất cả lệnh</option>
              <option value="BUY">MUA (BUY)</option>
              <option value="SELL">BÁN (SELL)</option>
              <option value="DIVIDEND">CỔ TỨC</option>
            </select>
            <button className="btn btn-secondary btn-sm" onClick={load}>Lọc</button>
          </div>
        </div>

        {loading ? (
          <div className="text-muted" style={{ padding: 20 }}>Đang tải...</div>
        ) : trades.length === 0 ? (
          <div className="text-muted" style={{ padding: 28, textAlign: "center" }}>
            Chưa có giao dịch nào. Bấm <strong>Ghi lệnh mới</strong> để bắt đầu ghi nhật ký!
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Ngày</th>
                  <th>Mã CP</th>
                  <th>Lệnh</th>
                  <th className="num">Khối lượng</th>
                  <th className="num">Giá (VNĐ)</th>
                  <th className="num">Tổng tiền</th>
                  <th>Chiến lược</th>
                  <th>Lý do & Bài học</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {trades.map((tr) => (
                  <tr key={tr.id}>
                    <td className="mono">{tr.trade_date || "—"}</td>
                    <td>
                      <button
                        className="btn btn-secondary btn-sm mono"
                        onClick={() => onOpenCompany(tr.ticker)}
                      >
                        {tr.ticker}
                      </button>
                    </td>
                    <td>
                      <span className={`badge ${tr.side === "BUY" ? "badge-green" : tr.side === "SELL" ? "badge-red" : "badge-warn"}`}>
                        {tr.side}
                      </span>
                    </td>
                    <td className="num">{fmtVND(tr.shares)}</td>
                    <td className="num">{fmtVND(tr.price)}</td>
                    <td className="num">{fmtVND(tr.shares * tr.price)}</td>
                    <td>{STRATEGY_LABELS[tr.strategy] || tr.strategy}</td>
                    <td style={{ maxWidth: 280 }}>
                      <div>{tr.reason || "—"}</div>
                      {tr.lesson && <div style={{ fontSize: 11, color: "var(--text-2)" }}>Bài học: {tr.lesson}</div>}
                    </td>
                    <td>
                      <button className="btn btn-danger btn-sm" onClick={() => handleDelete(tr.id)}>
                        <Trash2 size={13} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
