import { useState } from "react";
import { TrendingUp } from "lucide-react";
import { api, setToken } from "../api/client";

export default function AuthScreen({ onSuccess }) {
  const [mode, setMode] = useState("login");
  const [username, setUsername] = useState("");
  const [pin, setPin] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const fn = mode === "login" ? api.login : api.register;
      const res = await fn(username.trim().toLowerCase(), pin.trim());
      if (res.token) setToken(res.token);
      onSuccess(res.username);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-wrap">
      <div className="auth-card">
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 8 }}>
          <div className="brand-icon">
            <TrendingUp size={18} />
          </div>
          <div>
            <div style={{ fontSize: 18, fontWeight: 700 }}>Stock Hub</div>
            <div style={{ fontSize: 12, color: "var(--text-2)" }}>
              Hồ sơ doanh nghiệp & Nhật ký đầu tư
            </div>
          </div>
        </div>

        <div className="tabs" style={{ marginTop: 18, marginBottom: 16 }}>
          <button
            type="button"
            className={`tab-btn ${mode === "login" ? "active" : ""}`}
            onClick={() => { setMode("login"); setError(""); }}
          >
            Đăng nhập
          </button>
          <button
            type="button"
            className={`tab-btn ${mode === "register" ? "active" : ""}`}
            onClick={() => { setMode("register"); setError(""); }}
          >
            Tạo tài khoản
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label">Tên tài khoản</label>
            <input
              className="input"
              placeholder="vd: binhpv"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoFocus
              required
            />
          </div>
          <div className="form-group">
            <label className="form-label">Mã PIN (4 chữ số)</label>
            <input
              className="input mono"
              type="password"
              inputMode="numeric"
              maxLength={4}
              placeholder="••••"
              value={pin}
              onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
              required
            />
          </div>
          {error && (
            <div style={{ color: "#f87171", fontSize: 12, marginBottom: 12 }}>
              {error}
            </div>
          )}
          <button className="btn btn-primary" style={{ width: "100%" }} disabled={loading}>
            {loading ? "Đang xử lý..." : mode === "login" ? "Đăng nhập" : "Đăng ký & vào app"}
          </button>
        </form>
      </div>
    </div>
  );
}
