import { useEffect, useState } from "react";
import {
  LayoutDashboard, BookMarked, Wrench, Search, LogOut, TrendingUp,
} from "lucide-react";
import { api, setToken } from "./api/client";
import AuthScreen from "./components/AuthScreen";
import TradeModal from "./components/TradeModal";
import AddCompanyModal from "./components/AddCompanyModal";
import Dashboard from "./pages/Dashboard";
import CompanyHub from "./pages/CompanyHub";
import Journal from "./pages/Journal";
import Tools from "./pages/Tools";

export default function App() {
  const [user, setUser] = useState(null);
  const [authChecked, setAuthChecked] = useState(false);

  const [view, setView] = useState("dashboard"); // dashboard | company | journal | tools
  const [activeTicker, setActiveTicker] = useState("");
  const [searchText, setSearchText] = useState("");

  const [tradeModalTicker, setTradeModalTicker] = useState(null); // string | null
  const [addCompanyOpen, setAddCompanyOpen] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    api.me()
      .then((res) => {
        if (res.ok && res.username) setUser(res.username);
      })
      .catch(() => {})
      .finally(() => setAuthChecked(true));
  }, []);

  function openCompany(ticker) {
    const t = (ticker || "").trim().toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (t.length < 2) return;
    setActiveTicker(t);
    setView("company");
    setSearchText("");
  }

  async function handleLogout() {
    await api.logout().catch(() => {});
    setToken("");
    setUser(null);
  }

  if (!authChecked) {
    return <div className="auth-wrap text-muted">Đang khởi động Stock Hub...</div>;
  }

  if (!user) {
    return <AuthScreen onSuccess={(u) => setUser(u)} />;
  }

  const navItems = [
    { id: "dashboard", label: "Tổng quan", icon: LayoutDashboard },
    { id: "journal", label: "Nhật ký GD", icon: BookMarked },
    { id: "tools", label: "Công cụ", icon: Wrench },
  ];

  return (
    <div className="app-shell">
      {/* Desktop Sidebar */}
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon"><TrendingUp size={17} /></div>
          <span>Stock Hub</span>
        </div>
        <nav className="nav-list">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = view === item.id || (view === "company" && item.id === "dashboard");
            return (
              <button
                key={item.id}
                className={`nav-item ${active ? "active" : ""}`}
                onClick={() => setView(item.id)}
              >
                <Icon size={17} /> {item.label}
              </button>
            );
          })}
        </nav>
        <div className="sidebar-footer">
          <div style={{ fontSize: 13 }}>
            <div style={{ fontWeight: 600 }}>{user}</div>
            <div style={{ fontSize: 11, color: "var(--text-3)" }}>Personal Workspace</div>
          </div>
          <button className="btn btn-secondary btn-sm" onClick={handleLogout} title="Đăng xuất">
            <LogOut size={14} />
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="main-area">
        <header className="topbar">
          <form
            className="quick-search"
            onSubmit={(e) => {
              e.preventDefault();
              openCompany(searchText);
            }}
          >
            <Search size={15} className="text-muted" />
            <input
              placeholder="Mở nhanh hồ sơ mã CP (vd: FPT, VCB, HPG) + Enter"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value.toUpperCase())}
            />
          </form>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span className="badge badge-indigo mono">{user}</span>
          </div>
        </header>

        <main className="content">
          {view === "dashboard" && (
            <Dashboard
              refreshKey={refreshKey}
              onOpenCompany={openCompany}
              onOpenTradeModal={(t) => setTradeModalTicker(t ?? "")}
              onOpenAddCompany={() => setAddCompanyOpen(true)}
            />
          )}
          {view === "company" && activeTicker && (
            <CompanyHub
              ticker={activeTicker}
              refreshKey={refreshKey}
              onBack={() => setView("dashboard")}
              onOpenTradeModal={(t) => setTradeModalTicker(t ?? activeTicker)}
            />
          )}
          {view === "journal" && (
            <Journal
              refreshKey={refreshKey}
              onOpenCompany={openCompany}
              onOpenTradeModal={(t) => setTradeModalTicker(t ?? "")}
            />
          )}
          {view === "tools" && <Tools />}
        </main>
      </div>

      {/* Mobile Bottom Nav */}
      <nav className="mobile-nav">
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = view === item.id;
          return (
            <button key={item.id} className={active ? "active" : ""} onClick={() => setView(item.id)}>
              <Icon size={18} />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Modals */}
      {tradeModalTicker !== null && (
        <TradeModal
          defaultTicker={tradeModalTicker}
          onClose={() => setTradeModalTicker(null)}
          onSaved={() => setRefreshKey((k) => k + 1)}
        />
      )}
      {addCompanyOpen && (
        <AddCompanyModal
          onClose={() => setAddCompanyOpen(false)}
          onSaved={(c) => {
            setRefreshKey((k) => k + 1);
            if (c?.ticker) openCompany(c.ticker);
          }}
        />
      )}
    </div>
  );
}
