import { useEffect, useState } from "react";
import {
  ArrowLeft, BookOpen, BarChart3, LineChart, History, Sparkles,
  Plus, Save, Trash2, RefreshCw, Edit3, CheckCircle2, XCircle,
} from "lucide-react";
import { api } from "../api/client";
import StockChart from "../components/StockChart";
import AddCompanyModal from "../components/AddCompanyModal";
import { fmtVND, fmtBillion, fmtPct, pnlClass, STATUS_LABELS, NOTE_CATEGORIES, STRATEGY_LABELS } from "../utils/format";

export default function CompanyHub({ ticker, onBack, onOpenTradeModal, refreshKey }) {
  const [tab, setTab] = useState("overview");
  const [company, setCompany] = useState(null);
  const [notes, setNotes] = useState([]);
  const [trades, setTrades] = useState([]);
  const [thesisDraft, setThesisDraft] = useState("");
  const [savingThesis, setSavingThesis] = useState(false);
  const [editModal, setEditModal] = useState(false);

  // Note form
  const [noteTitle, setNoteTitle] = useState("");
  const [noteCat, setNoteCat] = useState("note");
  const [noteContent, setNoteContent] = useState("");

  // Market data tabs
  const [fund, setFund] = useState(null);
  const [fundLoading, setFundLoading] = useState(false);
  const [fundErr, setFundErr] = useState("");

  const [tech, setTech] = useState(null);
  const [techPeriod, setTechPeriod] = useState(120);
  const [techLoading, setTechLoading] = useState(false);
  const [techErr, setTechErr] = useState("");

  const [aiData, setAiData] = useState(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiErr, setAiErr] = useState("");

  async function loadCompany() {
    try {
      const res = await api.getCompany(ticker);
      setCompany(res.company);
      setNotes(res.notes || []);
      setTrades(res.trades || []);
      setThesisDraft(res.company?.thesis_md || "");
    } catch (e) {
      console.error(e);
    }
  }

  async function loadFundamental(refresh = false) {
    setFundLoading(true);
    setFundErr("");
    try {
      const res = await api.fundamental(ticker, refresh);
      setFund(res);
    } catch (e) {
      setFundErr(e.message);
    } finally {
      setFundLoading(false);
    }
  }

  async function loadTechnical(period = techPeriod, refresh = false) {
    setTechLoading(true);
    setTechErr("");
    try {
      const res = await api.technical(ticker, period, refresh);
      setTech(res);
    } catch (e) {
      setTechErr(e.message);
    } finally {
      setTechLoading(false);
    }
  }

  async function runAIReport() {
    setAiLoading(true);
    setAiErr("");
    try {
      const res = await api.aiReport(ticker);
      setAiData(res);
    } catch (e) {
      setAiErr(e.message);
    } finally {
      setAiLoading(false);
    }
  }

  useEffect(() => {
    setFund(null);
    setTech(null);
    setAiData(null);
    setTab("overview");
    loadCompany();
  }, [ticker, refreshKey]);

  useEffect(() => {
    if (tab === "fundamental" && !fund && !fundLoading) loadFundamental(false);
    if (tab === "technical" && !tech && !techLoading) loadTechnical(techPeriod, false);
  }, [tab]);

  async function handleSaveThesis() {
    setSavingThesis(true);
    try {
      const res = await api.upsertCompany({
        ...(company || {}),
        ticker,
        thesis_md: thesisDraft,
      });
      setCompany({ ...res.company, saved: true });
    } finally {
      setSavingThesis(false);
    }
  }

  async function handleAddNote(e) {
    e.preventDefault();
    if (!noteTitle.trim()) return;
    const res = await api.addNote(ticker, {
      title: noteTitle.trim(),
      category: noteCat,
      content_md: noteContent.trim(),
    });
    setNotes(res.notes || []);
    setNoteTitle("");
    setNoteContent("");
  }

  async function handleDeleteNote(id) {
    await api.deleteNote(ticker, id);
    setNotes((prev) => prev.filter((n) => n.id !== id));
  }

  const st = STATUS_LABELS[company?.status] || STATUS_LABELS.watching;

  return (
    <div>
      {/* Header */}
      <div className="card-header" style={{ flexWrap: "wrap", marginBottom: 16 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <button className="btn btn-secondary btn-sm" onClick={onBack}>
            <ArrowLeft size={14} /> Quay lại
          </button>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
              <h1 className="mono" style={{ fontSize: 24, fontWeight: 700 }}>{ticker}</h1>
              <span className="badge badge-muted">{company?.exchange || "HOSE"}</span>
              <span className={`badge ${st.cls}`}>{st.label}</span>
              {tech?.latest?.price_vnd ? (
                <span className="mono" style={{ fontSize: 16, fontWeight: 700 }}>
                  {fmtVND(tech.latest.price_vnd)} đ{" "}
                  <span className={pnlClass(tech.latest.change_pct)} style={{ fontSize: 13 }}>
                    ({fmtPct(tech.latest.change_pct)})
                  </span>
                </span>
              ) : null}
            </div>
            <div style={{ fontSize: 13, color: "var(--text-2)" }}>
              {company?.name || "Hồ sơ doanh nghiệp"}{company?.sector ? ` • ${company.sector}` : ""}
            </div>
          </div>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <button className="btn btn-secondary" onClick={() => setEditModal(true)}>
            <Edit3 size={14} /> Sửa hồ sơ
          </button>
          <button className="btn btn-primary" onClick={() => onOpenTradeModal(ticker)}>
            <Plus size={14} /> Ghi lệnh {ticker}
          </button>
        </div>
      </div>

      {/* Sub-tabs */}
      <div className="tabs">
        {[
          { id: "overview", label: "Tổng quan & Ghi chú", icon: BookOpen },
          { id: "fundamental", label: "Cơ bản (Buffett)", icon: BarChart3 },
          { id: "technical", label: "Biểu đồ & Kỹ thuật", icon: LineChart },
          { id: "trades", label: `Giao dịch (${trades.length})`, icon: History },
          { id: "ai", label: "Báo cáo AI", icon: Sparkles },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              className={`tab-btn ${tab === t.id ? "active" : ""}`}
              onClick={() => setTab(t.id)}
            >
              <Icon size={15} /> {t.label}
            </button>
          );
        })}
      </div>

      {/* TAB 1: OVERVIEW & NOTES */}
      {tab === "overview" && (
        <div className="grid-2">
          <div className="card">
            <div className="card-header">
              <div className="card-title">Luận điểm đầu tư & Mục tiêu giá</div>
              <button className="btn btn-primary btn-sm" onClick={handleSaveThesis} disabled={savingThesis}>
                <Save size={13} /> {savingThesis ? "Đang lưu..." : "Lưu luận điểm"}
              </button>
            </div>

            <div className="kpi-grid" style={{ gridTemplateColumns: "repeat(3, 1fr)", marginBottom: 14 }}>
              <div className="kpi-card" style={{ padding: 12 }}>
                <div className="kpi-label">Vùng mua</div>
                <div className="mono text-up" style={{ fontWeight: 700 }}>
                  {company?.target_buy ? `${fmtVND(company.target_buy)} đ` : "—"}
                </div>
              </div>
              <div className="kpi-card" style={{ padding: 12 }}>
                <div className="kpi-label">Mục tiêu bán</div>
                <div className="mono" style={{ fontWeight: 700 }}>
                  {company?.target_sell ? `${fmtVND(company.target_sell)} đ` : "—"}
                </div>
              </div>
              <div className="kpi-card" style={{ padding: 12 }}>
                <div className="kpi-label">Cắt lỗ (SL)</div>
                <div className="mono text-down" style={{ fontWeight: 700 }}>
                  {company?.stop_loss ? `${fmtVND(company.stop_loss)} đ` : "—"}
                </div>
              </div>
            </div>

            <textarea
              className="textarea"
              style={{ minHeight: 220 }}
              placeholder="Ghi lại luận điểm cốt lõi về doanh nghiệp: lợi thế cạnh tranh (moat), động lực tăng trưởng, định giá hợp lý, rủi ro chính..."
              value={thesisDraft}
              onChange={(e) => setThesisDraft(e.target.value)}
            />
          </div>

          <div className="card">
            <div className="card-header">
              <div className="card-title">Nhật ký nghiên cứu ({notes.length})</div>
            </div>
            <form onSubmit={handleAddNote} style={{ marginBottom: 16 }}>
              <div className="form-row">
                <div className="form-group" style={{ gridColumn: "span 2" }}>
                  <input
                    className="input"
                    placeholder="Tiêu đề ghi chú (vd: BCTC Q4 tăng trưởng 25%)..."
                    value={noteTitle}
                    onChange={(e) => setNoteTitle(e.target.value)}
                    required
                  />
                </div>
                <div className="form-group">
                  <select className="select" value={noteCat} onChange={(e) => setNoteCat(e.target.value)}>
                    {Object.entries(NOTE_CATEGORIES).map(([k, v]) => (
                      <option key={k} value={k}>{v}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="form-group">
                <textarea
                  className="textarea"
                  style={{ minHeight: 74 }}
                  placeholder="Nội dung chi tiết, số liệu hoặc link bài viết..."
                  value={noteContent}
                  onChange={(e) => setNoteContent(e.target.value)}
                />
              </div>
              <button className="btn btn-secondary btn-sm">
                <Plus size={13} /> Thêm ghi chú
              </button>
            </form>

            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {notes.length === 0 ? (
                <div className="text-muted" style={{ fontSize: 13 }}>Chưa có ghi chú nào cho {ticker}.</div>
              ) : (
                notes.map((n) => (
                  <div key={n.id} style={{ background: "var(--bg)", border: "1px solid var(--border)", borderRadius: 10, padding: 12 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <span className="badge badge-indigo">{NOTE_CATEGORIES[n.category] || n.category}</span>
                        <strong style={{ fontSize: 13 }}>{n.title}</strong>
                      </div>
                      <button className="btn btn-danger btn-sm" onClick={() => handleDeleteNote(n.id)}>
                        <Trash2 size={12} />
                      </button>
                    </div>
                    {n.content_md && <div className="prose" style={{ fontSize: 12.5 }}>{n.content_md}</div>}
                    <div style={{ fontSize: 11, color: "var(--text-3)", marginTop: 6 }}>
                      {String(n.created_at || "").slice(0, 16)}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: FUNDAMENTAL */}
      {tab === "fundamental" && (
        <div>
          <div className="card-header">
            <div className="card-title">
              Phân tích Cơ bản & 14 Tiêu chí Buffett {fund?.is_bank ? "(Ngân hàng)" : ""}
            </div>
            <button className="btn btn-secondary btn-sm" onClick={() => loadFundamental(true)} disabled={fundLoading}>
              <RefreshCw size={13} /> Làm mới BCTC
            </button>
          </div>
          {fundLoading && <div className="card text-muted">Đang tải báo cáo tài chính từ vnstock...</div>}
          {fundErr && <div className="card text-down">{fundErr}</div>}
          {fund && !fundLoading && (
            <>
              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Điểm Buffett</div>
                  <div className="kpi-value">{fund.buffett?.score ?? 0} / 14</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">ROE / ROA</div>
                  <div className="kpi-value">{fund.buffett?.key_metrics?.roe ?? "—"}%</div>
                  <div className="kpi-sub text-muted">ROA: {fund.buffett?.key_metrics?.roa ?? "—"}%</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Biên LN Gộp</div>
                  <div className="kpi-value">{fund.buffett?.key_metrics?.gross_margin ?? "—"}%</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">P/E • CAGR LNTT</div>
                  <div className="kpi-value">{fund.buffett?.key_metrics?.pe || "—"}x</div>
                  <div className="kpi-sub text-muted">CAGR: {fund.buffett?.key_metrics?.cagr_lntt ?? "—"}%</div>
                </div>
              </div>

              <div className="card" style={{ marginBottom: 16 }}>
                <div className="card-title" style={{ marginBottom: 12 }}>Số liệu 5 năm (tỷ VNĐ)</div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Chỉ tiêu</th>
                        {(fund.years || []).map((y, idx) => <th key={idx} className="num">{y || "—"}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {[
                        { label: "Doanh thu thuần", key: "dt" },
                        { label: "Lợi nhuận gộp", key: "lng" },
                        { label: "LN trước thuế", key: "lntt" },
                        { label: "LN sau thuế", key: "lnst" },
                        { label: "Vốn chủ sở hữu", key: "vcsh" },
                        { label: "Tổng tài sản", key: "ts" },
                      ].map((row) => (
                        <tr key={row.key}>
                          <td>{row.label}</td>
                          {(fund.data?.[row.key] || []).map((v, i) => (
                            <td key={i} className="num">{fmtBillion(v)}</td>
                          ))}
                        </tr>
                      ))}
                      <tr>
                        <td>ROE (%)</td>
                        {(fund.data?.roe_arr || []).map((v, i) => <td key={i} className="num">{v != null ? `${v}%` : "—"}</td>)}
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="card">
                <div className="card-title" style={{ marginBottom: 12 }}>Checklist 14 tiêu chí Buffett</div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>#</th>
                        <th>Tiêu chí</th>
                        <th>Ngưỡng</th>
                        <th>Kết quả</th>
                        <th>Đánh giá</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(fund.buffett?.details || []).map((d) => (
                        <tr key={d.num}>
                          <td className="mono">{d.num}</td>
                          <td>{d.label}</td>
                          <td className="text-muted">{d.threshold}</td>
                          <td className="mono">{d.result}</td>
                          <td>
                            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }} className={d.passed ? "text-up" : "text-down"}>
                              {d.passed ? <CheckCircle2 size={14} /> : <XCircle size={14} />}
                              {d.remark}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 3: TECHNICAL & CHART */}
      {tab === "technical" && (
        <div>
          <div className="card-header">
            <div style={{ display: "flex", gap: 6 }}>
              {[60, 120, 240].map((p) => (
                <button
                  key={p}
                  className={`btn btn-sm ${techPeriod === p ? "btn-primary" : "btn-secondary"}`}
                  onClick={() => { setTechPeriod(p); loadTechnical(p, false); }}
                >
                  {p} phiên
                </button>
              ))}
            </div>
            <button className="btn btn-secondary btn-sm" onClick={() => loadTechnical(techPeriod, true)} disabled={techLoading}>
              <RefreshCw size={13} /> Cập nhật
            </button>
          </div>

          {techLoading && <div className="card text-muted">Đang tải dữ liệu giá & chỉ báo kỹ thuật...</div>}
          {techErr && <div className="card text-down">{techErr}</div>}

          {tech && !techLoading && (
            <>
              <div className="card" style={{ marginBottom: 16 }}>
                <StockChart history={tech.history} trades={trades} height={390} />
              </div>

              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Nhận định Kỹ thuật</div>
                  <div className="kpi-value" style={{ fontSize: 18 }}>{tech.verdict}</div>
                  <div className="kpi-sub text-muted">RSI(14): {tech.latest?.rsi ?? "—"} • MACD: {tech.latest?.macd ?? "—"}</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Ichimoku Cloud</div>
                  <div className="kpi-value" style={{ fontSize: 18 }}>{tech.ichimoku?.position || "—"}</div>
                  <div className="kpi-sub text-muted">Tenkan {tech.ichimoku?.tenkan} / Kijun {tech.ichimoku?.kijun}</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Fibonacci (60 phiên)</div>
                  <div style={{ fontSize: 13, fontWeight: 600, marginTop: 4 }}>{tech.fibonacci?.current_zone || "—"}</div>
                  <div className="kpi-sub text-muted">Đỉnh {tech.fibonacci?.high} / Đáy {tech.fibonacci?.low}</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Khối lượng (so với TB20)</div>
                  <div className="kpi-value" style={{ fontSize: 18 }}>{tech.volume_signal?.vol_ratio ?? 1}x</div>
                  <div className="kpi-sub text-muted">{tech.volume_signal?.warning || "Bình thường"}</div>
                </div>
              </div>

              <div className="card">
                <div className="card-title" style={{ marginBottom: 10 }}>Tín hiệu kỹ thuật chi tiết</div>
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {(tech.signals || []).map((s, idx) => (
                    <div key={idx} style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}>
                      <span className={`badge ${s.type === "bull" ? "badge-green" : s.type === "bear" ? "badge-red" : "badge-muted"}`}>
                        {s.type === "bull" ? "TĂNG" : s.type === "bear" ? "GIẢM" : "TRUNG LẬP"}
                      </span>
                      <span>{s.text}</span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 4: TRADES FOR THIS TICKER */}
      {tab === "trades" && (
        <div className="card">
          <div className="card-header">
            <div className="card-title">Lịch sử giao dịch {ticker}</div>
            <button className="btn btn-primary btn-sm" onClick={() => onOpenTradeModal(ticker)}>
              <Plus size={13} /> Ghi lệnh mới
            </button>
          </div>
          {trades.length === 0 ? (
            <div className="text-muted">Chưa có giao dịch nào cho {ticker}.</div>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Ngày</th>
                    <th>Lệnh</th>
                    <th className="num">SL</th>
                    <th className="num">Giá (VNĐ)</th>
                    <th className="num">Giá trị</th>
                    <th>Chiến lược</th>
                    <th>Lý do / Bài học</th>
                  </tr>
                </thead>
                <tbody>
                  {trades.map((tr) => (
                    <tr key={tr.id}>
                      <td className="mono">{tr.trade_date || "—"}</td>
                      <td>
                        <span className={`badge ${tr.side === "BUY" ? "badge-green" : tr.side === "SELL" ? "badge-red" : "badge-warn"}`}>
                          {tr.side}
                        </span>
                      </td>
                      <td className="num">{fmtVND(tr.shares)}</td>
                      <td className="num">{fmtVND(tr.price)}</td>
                      <td className="num">{fmtVND(tr.shares * tr.price)}</td>
                      <td>{STRATEGY_LABELS[tr.strategy] || tr.strategy}</td>
                      <td style={{ maxWidth: 320 }}>
                        <div>{tr.reason || "—"}</div>
                        {tr.lesson && <div style={{ fontSize: 11, color: "var(--text-2)" }}>Bài học: {tr.lesson}</div>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* TAB 5: AI REPORT */}
      {tab === "ai" && (
        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Báo cáo tổng hợp AI (Claude)</div>
              <div style={{ fontSize: 12, color: "var(--text-2)" }}>
                Kết hợp BCTC + Kỹ thuật + Tin tức + Luận điểm & Ghi chú riêng của bạn về {ticker}
              </div>
            </div>
            <button className="btn btn-primary" onClick={runAIReport} disabled={aiLoading}>
              <Sparkles size={14} /> {aiLoading ? "AI đang phân tích..." : "Tạo báo cáo AI"}
            </button>
          </div>
          {aiErr && <div className="text-down" style={{ marginBottom: 12 }}>{aiErr}</div>}
          {aiData && (
            <div>
              <div style={{ display: "flex", gap: 10, marginBottom: 16, flexWrap: "wrap" }}>
                <span className="badge badge-indigo">Khuyến nghị tổng hợp: {aiData.signal?.verdict}</span>
                <span className="badge badge-muted">Điểm tổng: {aiData.signal?.combined_score}/100</span>
                <span className="badge badge-muted">Buffett: {aiData.fundamental?.score}/14</span>
              </div>
              <div className="prose" style={{ background: "var(--bg)", padding: 16, borderRadius: 10, border: "1px solid var(--border)" }}>
                {aiData.report}
              </div>
            </div>
          )}
        </div>
      )}

      {editModal && (
        <AddCompanyModal
          initial={company || { ticker }}
          onClose={() => setEditModal(false)}
          onSaved={() => loadCompany()}
        />
      )}
    </div>
  );
}
