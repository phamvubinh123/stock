import { useState } from "react";
import { X } from "lucide-react";
import { api } from "../api/client";

export default function TradeModal({ defaultTicker = "", onClose, onSaved }) {
  const today = new Date().toISOString().slice(0, 10);
  const [form, setForm] = useState({
    ticker: defaultTicker,
    side: "BUY",
    shares: "",
    price: "",
    fee: "",
    tax: "",
    trade_date: today,
    strategy: "long_term",
    reason: "",
    lesson: "",
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  function set(k, v) {
    setForm((prev) => ({ ...prev, [k]: v }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      await api.createTrade({
        ...form,
        ticker: form.ticker.toUpperCase().trim(),
        shares: Number(form.shares),
        price: Number(form.price),
        fee: Number(form.fee || 0),
        tax: Number(form.tax || 0),
      });
      onSaved?.();
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="card-header">
          <div className="card-title">Ghi nhật ký giao dịch</div>
          <button className="btn btn-secondary btn-sm" onClick={onClose}>
            <X size={14} />
          </button>
        </div>
        <form onSubmit={handleSubmit}>
          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Mã CP *</label>
              <input
                className="input mono"
                value={form.ticker}
                onChange={(e) => set("ticker", e.target.value.toUpperCase())}
                placeholder="FPT"
                required
              />
            </div>
            <div className="form-group">
              <label className="form-label">Loại lệnh</label>
              <select className="select" value={form.side} onChange={(e) => set("side", e.target.value)}>
                <option value="BUY">MUA (BUY)</option>
                <option value="SELL">BÁN (SELL)</option>
                <option value="DIVIDEND">CỔ TỨC TIỀN</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Ngày giao dịch</label>
              <input
                className="input"
                type="date"
                value={form.trade_date}
                onChange={(e) => set("trade_date", e.target.value)}
                required
              />
            </div>
          </div>

          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Khối lượng (CP) *</label>
              <input
                className="input mono"
                type="number"
                step="any"
                placeholder="1000"
                value={form.shares}
                onChange={(e) => set("shares", e.target.value)}
                required
              />
            </div>
            <div className="form-group">
              <label className="form-label">Giá (VNĐ đầy đủ) *</label>
              <input
                className="input mono"
                type="number"
                step="any"
                placeholder="85000"
                value={form.price}
                onChange={(e) => set("price", e.target.value)}
                required
              />
            </div>
          </div>

          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Phí GD (VNĐ)</label>
              <input
                className="input mono"
                type="number"
                step="any"
                placeholder="0"
                value={form.fee}
                onChange={(e) => set("fee", e.target.value)}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Thuế (VNĐ)</label>
              <input
                className="input mono"
                type="number"
                step="any"
                placeholder="0"
                value={form.tax}
                onChange={(e) => set("tax", e.target.value)}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Chiến lược</label>
              <select className="select" value={form.strategy} onChange={(e) => set("strategy", e.target.value)}>
                <option value="long_term">Dài hạn</option>
                <option value="dca">Tích sản DCA</option>
                <option value="swing">Lướt sóng</option>
                <option value="dao_hang">Đảo hàng</option>
              </select>
            </div>
          </div>

          <div className="form-group">
            <label className="form-label">Lý do vào / ra lệnh</label>
            <textarea
              className="textarea"
              style={{ minHeight: 72 }}
              placeholder="Tại sao mua/bán ở mức giá này? Bám sát luận điểm nào?"
              value={form.reason}
              onChange={(e) => set("reason", e.target.value)}
            />
          </div>

          <div className="form-group">
            <label className="form-label">Bài học / Ghi chú thêm</label>
            <input
              className="input"
              placeholder="Tâm lý lúc vào lệnh, điểm cần rút kinh nghiệm..."
              value={form.lesson}
              onChange={(e) => set("lesson", e.target.value)}
            />
          </div>

          {error && <div style={{ color: "#f87171", fontSize: 12, marginBottom: 10 }}>{error}</div>}
          <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn btn-secondary" onClick={onClose}>Hủy</button>
            <button className="btn btn-primary" disabled={saving}>
              {saving ? "Đang lưu..." : "Lưu giao dịch"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
