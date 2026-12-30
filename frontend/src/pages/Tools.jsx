import { useEffect, useState } from "react";
import { Calculator, Bell, Trash2, Plus } from "lucide-react";
import { api } from "../api/client";
import { fmtVND, fmtPct, pnlClass } from "../utils/format";

export default function Tools() {
  // Avg price calc
  const [avgForm, setAvgForm] = useState({ ticker: "", cur_shares: "", cur_price: "", add_shares: "", add_price: "" });
  const [avgRes, setAvgRes] = useState(null);

  // Dao hang calc
  const [dhForm, setDhForm] = useState({ ticker: "", shares: "", avg_price: "", sell_price: "", rebuy_price: "" });
  const [dhRes, setDhRes] = useState(null);

  // Alerts
  const [alerts, setAlerts] = useState([]);
  const [alertForm, setAlertForm] = useState({ ticker: "", type: "price_below", value: "" });

  async function loadAlerts() {
    const res = await api.listAlerts();
    setAlerts(res.alerts || []);
  }

  useEffect(() => {
    loadAlerts();
  }, []);

  async function submitAvg(e) {
    e.preventDefault();
    const res = await api.calcAvgPrice(avgForm);
    setAvgRes(res);
  }

  async function submitDh(e) {
    e.preventDefault();
    const res = await api.calcDaoHang(dhForm);
    setDhRes(res);
  }

  async function submitAlert(e) {
    e.preventDefault();
    await api.createAlert({ ...alertForm, ticker: alertForm.ticker.toUpperCase(), value: Number(alertForm.value) });
    setAlertForm({ ticker: "", type: "price_below", value: "" });
    loadAlerts();
  }

  async function removeAlert(id) {
    await api.deleteAlert(id);
    setAlerts((prev) => prev.filter((a) => a.id !== id));
  }

  return (
    <div>
      <div style={{ marginBottom: 18 }}>
        <h1 style={{ fontSize: 22, fontWeight: 700 }}>Công cụ & Cảnh báo</h1>
        <div style={{ fontSize: 13, color: "var(--text-2)" }}>
          Tính toán trung bình giá, đảo hàng và thiết lập cảnh báo giá / RSI
        </div>
      </div>

      <div className="grid-2" style={{ marginBottom: 16 }}>
        {/* Avg Price Calculator */}
        <div className="card">
          <div className="card-header">
            <div className="card-title"><Calculator size={16} /> Tính Trung bình giá</div>
          </div>
          <form onSubmit={submitAvg}>
            <div className="form-group">
              <label className="form-label">Mã CP (tuỳ chọn)</label>
              <input className="input mono" placeholder="FPT" value={avgForm.ticker} onChange={(e) => setAvgForm({ ...avgForm, ticker: e.target.value.toUpperCase() })} />
            </div>
            <div className="form-row">
              <div className="form-group">
                <label className="form-label">SL đang giữ</label>
                <input className="input mono" type="number" required value={avgForm.cur_shares} onChange={(e) => setAvgForm({ ...avgForm, cur_shares: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Giá vốn hiện tại (VNĐ)</label>
                <input className="input mono" type="number" required value={avgForm.cur_price} onChange={(e) => setAvgForm({ ...avgForm, cur_price: e.target.value })} />
              </div>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label className="form-label">SL mua thêm</label>
                <input className="input mono" type="number" required value={avgForm.add_shares} onChange={(e) => setAvgForm({ ...avgForm, add_shares: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Giá mua thêm (VNĐ)</label>
                <input className="input mono" type="number" required value={avgForm.add_price} onChange={(e) => setAvgForm({ ...avgForm, add_price: e.target.value })} />
              </div>
            </div>
            <button className="btn btn-primary btn-sm">Tính toán</button>
          </form>
          {avgRes && (
            <div style={{ marginTop: 14, padding: 12, background: "var(--bg)", borderRadius: 10, border: "1px solid var(--border)" }}>
              <div>Giá TB mới: <strong className="mono">{fmtVND(avgRes.new_avg_price)} đ</strong> ({fmtPct(avgRes.diff_pct)})</div>
              <div className="text-muted" style={{ fontSize: 12 }}>
                Tổng SL: {fmtVND(avgRes.total_shares)} CP • Tổng vốn: {fmtVND(avgRes.total_cost)} đ
              </div>
            </div>
          )}
        </div>

        {/* Dao Hang Calculator */}
        <div className="card">
          <div className="card-header">
            <div className="card-title"><Calculator size={16} /> Tính Đảo hàng (T0)</div>
          </div>
          <form onSubmit={submitDh}>
            <div className="form-row">
              <div className="form-group">
                <label className="form-label">Mã CP</label>
                <input className="input mono" placeholder="HPG" value={dhForm.ticker} onChange={(e) => setDhForm({ ...dhForm, ticker: e.target.value.toUpperCase() })} />
              </div>
              <div className="form-group">
                <label className="form-label">SL đảo</label>
                <input className="input mono" type="number" required value={dhForm.shares} onChange={(e) => setDhForm({ ...dhForm, shares: e.target.value })} />
              </div>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label className="form-label">Giá vốn cũ (VNĐ)</label>
                <input className="input mono" type="number" value={dhForm.avg_price} onChange={(e) => setDhForm({ ...dhForm, avg_price: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Giá bán (VNĐ)</label>
                <input className="input mono" type="number" required value={dhForm.sell_price} onChange={(e) => setDhForm({ ...dhForm, sell_price: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Giá mua lại (VNĐ)</label>
                <input className="input mono" type="number" required value={dhForm.rebuy_price} onChange={(e) => setDhForm({ ...dhForm, rebuy_price: e.target.value })} />
              </div>
            </div>
            <button className="btn btn-primary btn-sm">Tính đảo hàng</button>
          </form>
          {dhRes && (
            <div style={{ marginTop: 14, padding: 12, background: "var(--bg)", borderRadius: 10, border: "1px solid var(--border)" }}>
              <div>Chênh lệch ròng (sau phí & thuế): <strong className={`mono ${pnlClass(dhRes.net_gain)}`}>{fmtVND(dhRes.net_gain)} đ</strong></div>
              <div className="text-muted" style={{ fontSize: 12 }}>
                Giá vốn sau đảo: <strong className="mono">{fmtVND(dhRes.new_avg_price)} đ</strong>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Alerts */}
      <div className="card">
        <div className="card-header">
          <div className="card-title"><Bell size={16} /> Cảnh báo giá & RSI ({alerts.length})</div>
        </div>
        <form onSubmit={submitAlert} style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 14 }}>
          <input
            className="input mono"
            style={{ width: 110 }}
            placeholder="Mã CP"
            value={alertForm.ticker}
            onChange={(e) => setAlertForm({ ...alertForm, ticker: e.target.value.toUpperCase() })}
            required
          />
          <select className="select" style={{ width: 190 }} value={alertForm.type} onChange={(e) => setAlertForm({ ...alertForm, type: e.target.value })}>
            <option value="price_below">Giá giảm dưới (nghìn đ)</option>
            <option value="price_above">Giá vượt trên (nghìn đ)</option>
            <option value="rsi_oversold">RSI dưới ngưỡng</option>
            <option value="rsi_overbought">RSI trên ngưỡng</option>
          </select>
          <input
            className="input mono"
            style={{ width: 120 }}
            type="number"
            step="any"
            placeholder="Ngưỡng"
            value={alertForm.value}
            onChange={(e) => setAlertForm({ ...alertForm, value: e.target.value })}
            required
          />
          <button className="btn btn-primary btn-sm"><Plus size={13} /> Tạo cảnh báo</button>
        </form>

        {alerts.length === 0 ? (
          <div className="text-muted" style={{ fontSize: 13 }}>Chưa có cảnh báo nào.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Mã CP</th>
                  <th>Điều kiện</th>
                  <th className="num">Ngưỡng</th>
                  <th>Trạng thái</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {alerts.map((a) => (
                  <tr key={a.id}>
                    <td className="mono"><strong>{a.ticker}</strong></td>
                    <td>{a.type}</td>
                    <td className="num">{a.value}</td>
                    <td>
                      <span className={`badge ${a.triggered_at ? "badge-warn" : "badge-green"}`}>
                        {a.triggered_at ? "Đã kích hoạt" : "Đang theo dõi"}
                      </span>
                    </td>
                    <td style={{ textAlign: "right" }}>
                      <button className="btn btn-danger btn-sm" onClick={() => removeAlert(a.id)}>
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
