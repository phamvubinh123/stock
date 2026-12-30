import { useState } from "react";
import { X } from "lucide-react";
import { api } from "../api/client";

export default function AddCompanyModal({ initial = null, onClose, onSaved }) {
  const [form, setForm] = useState({
    ticker: initial?.ticker || "",
    name: initial?.name || "",
    sector: initial?.sector || "",
    status: initial?.status || "watching",
    target_buy: initial?.target_buy ?? "",
    target_sell: initial?.target_sell ?? "",
    stop_loss: initial?.stop_loss ?? "",
    thesis_md: initial?.thesis_md || "",
    tagsText: (initial?.tags || []).join(", "),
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
      const tags = form.tagsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await api.upsertCompany({
        ticker: form.ticker.toUpperCase().trim(),
        name: form.name,
        sector: form.sector,
        status: form.status,
        target_buy: form.target_buy !== "" ? Number(form.target_buy) : null,
        target_sell: form.target_sell !== "" ? Number(form.target_sell) : null,
        stop_loss: form.stop_loss !== "" ? Number(form.stop_loss) : null,
        thesis_md: form.thesis_md,
        tags,
      });
      onSaved?.(res.company);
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
          <div className="card-title">{initial ? `Sửa hồ sơ ${initial.ticker}` : "Thêm doanh nghiệp theo dõi"}</div>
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
                disabled={Boolean(initial)}
                onChange={(e) => set("ticker", e.target.value.toUpperCase())}
                placeholder="FPT"
                required
              />
            </div>
            <div className="form-group">
              <label className="form-label">Trạng thái</label>
              <select className="select" value={form.status} onChange={(e) => set("status", e.target.value)}>
                <option value="watching">Đang theo dõi</option>
                <option value="holding">Đang nắm giữ</option>
                <option value="archived">Lưu trữ</option>
              </select>
            </div>
          </div>

          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Tên doanh nghiệp</label>
              <input className="input" value={form.name} onChange={(e) => set("name", e.target.value)} placeholder="CTCP FPT" />
            </div>
            <div className="form-group">
              <label className="form-label">Ngành</label>
              <input className="input" value={form.sector} onChange={(e) => set("sector", e.target.value)} placeholder="Công nghệ / Ngân hàng..." />
            </div>
          </div>

          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Vùng mua (VNĐ)</label>
              <input className="input mono" type="number" value={form.target_buy} onChange={(e) => set("target_buy", e.target.value)} placeholder="80000" />
            </div>
            <div className="form-group">
              <label className="form-label">Mục tiêu bán (VNĐ)</label>
              <input className="input mono" type="number" value={form.target_sell} onChange={(e) => set("target_sell", e.target.value)} placeholder="120000" />
            </div>
            <div className="form-group">
              <label className="form-label">Cắt lỗ (VNĐ)</label>
              <input className="input mono" type="number" value={form.stop_loss} onChange={(e) => set("stop_loss", e.target.value)} placeholder="72000" />
            </div>
          </div>

          <div className="form-group">
            <label className="form-label">Tags (phân cách dấu phẩy)</label>
            <input className="input" value={form.tagsText} onChange={(e) => set("tagsText", e.target.value)} placeholder="tăng trưởng, cổ tức, đầu ngành" />
          </div>

          <div className="form-group">
            <label className="form-label">Luận điểm đầu tư (Thesis)</label>
            <textarea
              className="textarea"
              placeholder="Lợi thế cạnh tranh, động lực tăng trưởng 1-3 năm, rủi ro cần theo dõi..."
              value={form.thesis_md}
              onChange={(e) => set("thesis_md", e.target.value)}
            />
          </div>

          {error && <div style={{ color: "#f87171", fontSize: 12, marginBottom: 10 }}>{error}</div>}
          <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn btn-secondary" onClick={onClose}>Hủy</button>
            <button className="btn btn-primary" disabled={saving}>
              {saving ? "Đang lưu..." : "Lưu hồ sơ"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
