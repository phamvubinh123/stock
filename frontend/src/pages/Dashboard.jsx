import { useEffect, useState } from "react";
import { Plus, RefreshCw, ArrowUpRight, Briefcase, Eye } from "lucide-react";
import { api } from "../api/client";
import { fmtVND, fmtPct, pnlClass, STATUS_LABELS } from "../utils/format";

export default function Dashboard({ onOpenCompany, onOpenTradeModal, onOpenAddCompany, refreshKey }) {
  const [companies, setCompanies] = useState([]);
  const [portfolio, setPortfolio] = useState(null);
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  async function load(refreshPrices = false) {
    if (refreshPrices) setRefreshing(true);
    else setLoading(true);
    try {
      const [cRes, pRes] = await Promise.all([
        api.listCompanies(),
        api.portfolioOverview(refreshPrices),
      ]);
      setCompanies(cRes.companies || []);
      setPortfolio(pRes);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => {
    load(false);
  }, [refreshKey]);

  const summary = portfolio?.summary || {};
  const holdings = portfolio?.holdings || [];
  const filteredCompanies = filter === "all" ? companies : companies.filter((c) => c.status === filter);

  return (
    <div>
      <div className="card-header" style={{ marginBottom: 18 }}>
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700 }}>Tổng quan & Doanh nghiệp</h1>
          <div style={{ fontSize: 13, color: "var(--text-2)" }}>
            Danh mục đang nắm giữ và danh sách doanh nghiệp bạn theo dõi
          </div>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button className="btn btn-secondary" onClick={() => load(true)} disabled={refreshing}>
            <RefreshCw size={14} className={refreshing ? "spin" : ""} />
            {refreshing ? "Đang cập nhật giá..." : "Cập nhật giá"}
          </button>
          <button className="btn btn-secondary" onClick={onOpenAddCompany}>
            <Plus size={14} /> Thêm doanh nghiệp
          </button>
          <button className="btn btn-primary" onClick={() => onOpenTradeModal("")}>
            <Plus size={14} /> Ghi lệnh
          </button>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Giá trị danh mục (NAV)</div>
          <div className="kpi-value">{fmtVND(summary.total_value)} đ</div>
          <div className="kpi-sub text-muted">Tổng vốn: {fmtVND(summary.total_cost)} đ</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Lãi / Lỗ chưa chốt</div>
          <div className={`kpi-value ${pnlClass(summary.unrealized_pnl)}`}>
            {summary.unrealized_pnl > 0 ? "+" : ""}{fmtVND(summary.unrealized_pnl)} đ
          </div>
          <div className={`kpi-sub ${pnlClass(summary.unrealized_pnl_pct)}`}>
            {fmtPct(summary.unrealized_pnl_pct)}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Lãi / Lỗ đã chốt + Cổ tức</div>
          <div className={`kpi-value ${pnlClass(summary.realized_pnl)}`}>
            {summary.realized_pnl > 0 ? "+" : ""}{fmtVND(summary.realized_pnl)} đ
          </div>
          <div className="kpi-sub text-muted">
            Cổ tức: {fmtVND(summary.total_dividends)} đ
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Thống kê giao dịch</div>
          <div className="kpi-value">
            {summary.win_rate != null ? `${summary.win_rate}%` : "—"}
          </div>
          <div className="kpi-sub text-muted">
            Win rate ({summary.closed_sells || 0} lệnh bán • {summary.total_trades || 0} tổng lệnh)
          </div>
        </div>
      </div>

      {/* Holdings table */}
      {holdings.length > 0 && (
        <div className="card" style={{ marginBottom: 20 }}>
          <div className="card-header">
            <div className="card-title">
              <Briefcase size={16} /> Danh mục đang nắm giữ ({holdings.length} mã)
            </div>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Mã CP</th>
                  <th className="num">Khối lượng</th>
                  <th className="num">Giá vốn TB</th>
                  <th className="num">Giá hiện tại</th>
                  <th className="num">Giá trị</th>
                  <th className="num">Tỷ trọng</th>
                  <th className="num">Lãi / Lỗ</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {holdings.map((h) => (
                  <tr key={h.ticker} style={{ cursor: "pointer" }} onClick={() => onOpenCompany(h.ticker)}>
                    <td><strong className="mono" style={{ fontSize: 14 }}>{h.ticker}</strong></td>
                    <td className="num">{fmtVND(h.shares)}</td>
                    <td className="num">{fmtVND(h.avg_price)}</td>
                    <td className="num">{h.cur_price ? fmtVND(h.cur_price) : "—"}</td>
                    <td className="num">{fmtVND(h.value)}</td>
                    <td className="num">{h.weight}%</td>
                    <td className={`num ${pnlClass(h.unrealized_pnl)}`}>
                      <div>{h.unrealized_pnl > 0 ? "+" : ""}{fmtVND(h.unrealized_pnl)}</div>
                      <div style={{ fontSize: 11 }}>{fmtPct(h.unrealized_pnl_pct)}</div>
                    </td>
                    <td style={{ textAlign: "right" }}>
                      <ArrowUpRight size={15} className="text-muted" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Tracked Companies Grid */}
      <div className="card">
        <div className="card-header" style={{ flexWrap: "wrap" }}>
          <div className="card-title">
            <Eye size={16} /> Hồ sơ Doanh nghiệp ({filteredCompanies.length})
          </div>
          <div style={{ display: "flex", gap: 6 }}>
            {[
              { id: "all", label: "Tất cả" },
              { id: "holding", label: "Đang giữ" },
              { id: "watching", label: "Theo dõi" },
              { id: "archived", label: "Lưu trữ" },
            ].map((f) => (
              <button
                key={f.id}
                className={`btn btn-sm ${filter === f.id ? "btn-primary" : "btn-secondary"}`}
                onClick={() => setFilter(f.id)}
              >
                {f.label}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <div className="text-muted" style={{ padding: 24, textAlign: "center" }}>Đang tải dữ liệu...</div>
        ) : filteredCompanies.length === 0 ? (
          <div className="text-muted" style={{ padding: 32, textAlign: "center" }}>
            Chưa có doanh nghiệp nào. Bấm <strong>Thêm doanh nghiệp</strong> hoặc gõ mã CP vào ô tìm kiếm phía trên để bắt đầu!
          </div>
        ) : (
          <div className="company-grid">
            {filteredCompanies.map((c) => {
              const st = STATUS_LABELS[c.status] || STATUS_LABELS.watching;
              const snap = c.snapshot || {};
              return (
                <div key={c.ticker} className="company-card" onClick={() => onOpenCompany(c.ticker)}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 8 }}>
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <span className="mono" style={{ fontSize: 17, fontWeight: 700 }}>{c.ticker}</span>
                        <span className="badge badge-muted">{c.exchange}</span>
                      </div>
                      <div style={{ fontSize: 12, color: "var(--text-2)", marginTop: 2 }}>
                        {c.name || c.sector || "Chưa cập nhật tên"}
                      </div>
                    </div>
                    <span className={`badge ${st.cls}`}>{st.label}</span>
                  </div>

                  <div style={{ display: "flex", gap: 12, marginTop: 10, fontSize: 12, flexWrap: "wrap" }}>
                    {snap.price_vnd ? (
                      <span className="mono"><strong>{fmtVND(snap.price_vnd)}đ</strong></span>
                    ) : null}
                    {snap.buffett_score != null && (
                      <span className="badge badge-indigo">Buffett {snap.buffett_score}/14</span>
                    )}
                    {snap.roe != null && (
                      <span className="text-muted">ROE {snap.roe}%</span>
                    )}
                    {snap.rsi != null && (
                      <span className="text-muted">RSI {snap.rsi}</span>
                    )}
                  </div>

                  {c.thesis_md ? (
                    <div
                      style={{
                        fontSize: 12,
                        color: "var(--text-2)",
                        marginTop: 10,
                        display: "-webkit-box",
                        WebkitLineClamp: 2,
                        WebkitBoxOrient: "vertical",
                        overflow: "hidden",
                      }}
                    >
                      {c.thesis_md}
                    </div>
                  ) : null}

                  {(c.target_buy || c.target_sell || c.stop_loss) && (
                    <div style={{ display: "flex", gap: 10, marginTop: 10, fontSize: 11, color: "var(--text-3)" }}>
                      {c.target_buy && <span>Mua: <strong className="mono text-up">{fmtVND(c.target_buy)}</strong></span>}
                      {c.target_sell && <span>Bán: <strong className="mono">{fmtVND(c.target_sell)}</strong></span>}
                      {c.stop_loss && <span>SL: <strong className="mono text-down">{fmtVND(c.stop_loss)}</strong></span>}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
