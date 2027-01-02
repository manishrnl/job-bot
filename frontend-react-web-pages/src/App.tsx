import { FormEvent, useEffect, useState } from "react";
import {
  BrowserRouter,
  Link,
  Navigate,
  NavLink,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { getAuthStatus, logout } from "./api";
import type { AuthState } from "./types";
import { AuthPage } from "./pages/AuthPage";
import { ApplicationsPage } from "./pages/ApplicationsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { HomePage } from "./pages/HomePage";
import { JobBotPage } from "./pages/JobBotPage";
import { JobBotTerminalPage } from "./pages/JobBotTerminalPage";
import { JobBotHistoryPage } from "./pages/JobBotHistoryPage";
import { SettingsPage } from "./pages/SettingsPage";
import CSVProfile from  "./pages/CSVProfilePage";

export type Theme = "light" | "dark";

function storedTheme(): Theme {
  return localStorage.getItem("jobbot-dashboard-theme") === "dark" ? "dark" : "light";
}

function storedSidebarHidden(): boolean {
  return localStorage.getItem("jobbot-dashboard-sidebar-hidden") === "true";
}

function appLogo(): string {
  return localStorage.getItem("jobbot-dashboard-theme") === "dark" ? "/assets/app-logo-dark.svg" : "/assets/app-logo-light.svg";
}

function pageTitle(path: string): string {
  if (path.startsWith("/excel-applications") || path.startsWith("/applications") || path.startsWith("/application"))
    return "Excel Applications Dashboard";
  if (path.startsWith("/csv-application")) return "CSV Applications Dashboard";
  if (path.startsWith("/overview")) return "Overview";
  if (path.startsWith("/jobbot/terminal")) return "Bot Terminal";
  if (path.startsWith("/jobbot/history")) return "Run History";
  if (path.startsWith("/jobbot")) return "JobBot Control Room";
  if (path.startsWith("/settings")) return "Workspace settings";
  return "Welcome to JobBot";
}

function DocumentTitle() {
  const location = useLocation();

  useEffect(() => {
    document.title = pageTitle(location.pathname);
  }, [location.pathname]);

  return null;
}

function LocalServiceError({ message, retry }: { message: string; retry: () => void }) {
  return (
    <main className="service-error-page">
      <section className="auth-card">
        <span className="brand-mark">J</span>
        <span className="eyebrow">LOCAL WORKSPACE</span>
        <h1>Could not reach JobBot</h1>
        <p>{message}</p>
        <button className="button button-primary" onClick={retry} type="button">Try again</button>
        <small>Start or restart the local services with <code>Start JobBot.cmd</code>.</small>
      </section>
    </main>
  );
}

function AuthGate({ theme, onToggleTheme }: { theme: Theme; onToggleTheme: () => void }) {
  const [auth, setAuth] = useState<AuthState | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = async () => {
    setLoading(true);
    setError("");
    try {
      setAuth(await getAuthStatus());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The local service is unavailable.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { void refresh(); }, []);

  if (loading) {
    return <main className="auth-loading"><span className="loading-spinner" />Connecting to your local workspace…</main>;
  }
  if (error) return <LocalServiceError message={error} retry={() => void refresh()} />;
  if (!auth?.authenticated) {
    return <AuthPage setupRequired={auth?.setupRequired ?? true} onAuthenticated={setAuth} />;
  }
  return (
    <Workspace
      auth={auth}
      onAuthChange={setAuth}
      onToggleTheme={onToggleTheme}
      theme={theme}
    />
  );
}

function Workspace({
  auth,
  onAuthChange,
  theme,
  onToggleTheme,
}: {
  auth: AuthState;
  onAuthChange: (auth: AuthState) => void;
  theme: Theme;
  onToggleTheme: () => void;
}) {
  const location = useLocation();
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [sidebarHidden, setSidebarHidden] = useState(storedSidebarHidden);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    setSearch(params.get("search") ?? "");
  }, [location.search]);

  useEffect(() => {
    localStorage.setItem("jobbot-dashboard-sidebar-hidden", String(sidebarHidden));
  }, [sidebarHidden]);

  useEffect(() => {
    document.documentElement.dataset.typeScale =
      location.pathname === "/overview" ? "dashboard" : "comfortable";
    return () => {
      delete document.documentElement.dataset.typeScale;
    };
  }, [location.pathname]);

  const updateSearch = (value: string) => {
    setSearch(value);
    const params = new URLSearchParams(
      ["/excel-applications", "/applications", "/application"].some((path) => location.pathname.startsWith(path))
        ? location.search
        : "",
    );
    if (value) params.set("search", value);
    else params.delete("search");
    const target = `/excel-applications${params.size ? `?${params.toString()}` : ""}`;
    if (`${location.pathname}${location.search}` !== target) {
      navigate(target, { replace: true });
    }
  };

  const submitSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const value = search.trim();
    const params = new URLSearchParams();
    if (value) params.set("search", value);
    navigate(`/excel-applications${params.size ? `?${params.toString()}` : ""}`);
  };

  const signOut = async () => {
    setError("");
    try {
      await logout();
      onAuthChange({ setupRequired: false, authenticated: false, username: null, profilePicture: null });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not sign out.");
    }
  };

  return (
    <div className={`workspace-shell${sidebarHidden ? " sidebar-hidden" : ""}`}>
      <aside className="workspace-sidebar" id="workspace-sidebar">
        <Link className="sidebar-brand" to="/" aria-label="JobBot home">
          <img src={appLogo()} alt="JobBot logo" className="app-logo" />
          {/*<span className="brand-mark">J</span> */}
          <span><strong>JobBot</strong><small>LOCAL WORKSPACE</small></span>
        </Link>
        <div className="sidebar-section-label">WORKSPACE</div>
        <nav className="sidebar-nav" aria-label="Main navigation">
          <NavLink end to="/" className={({ isActive }) => isActive ? "sidebar-link active" : "sidebar-link"}>
            <span className="sidebar-icon">🏠</span><span>Home</span>
          </NavLink>
          <NavLink to="/overview" className={({ isActive }) => isActive ? "sidebar-link active" : "sidebar-link"}>
            <span className="sidebar-icon">📊</span><span>Overview</span>
          </NavLink>
          <NavLink to="/excel-applications" className={({ isActive }) => isActive ? "sidebar-link active" : "sidebar-link"}>
            <span className="sidebar-icon">🦚</span><span>Excel Applications</span>
          </NavLink>
          <NavLink to="/csv-application" className={({ isActive }) => isActive ? "sidebar-link active" : "sidebar-link"}>
            <span className="sidebar-icon">📑</span><span>CSV Applications</span>
          </NavLink>
        </nav>
        <div className="sidebar-section-label sidebar-bot-label">BOT STUDIO</div>
        <nav className="sidebar-nav" aria-label="Bot Studio navigation">
          <NavLink end to="/jobbot" className={({ isActive }) => isActive ? "sidebar-link active" : "sidebar-link"}>
            <span className="sidebar-icon">🚀</span><span>Start Bot</span>
          </NavLink>
          <NavLink end={false} to="/jobbot/terminal" className={({ isActive }) => isActive ? "sidebar-link active" : "sidebar-link"}>
            <span className="sidebar-icon">🖥️</span><span>Terminal</span>
          </NavLink>
          <NavLink end to="/jobbot/history" className={({ isActive }) => isActive ? "sidebar-link active" : "sidebar-link"}>
            <span className="sidebar-icon">📜</span><span>Run History</span><span className="sidebar-new">LOCAL</span>
          </NavLink>
        </nav>
        <div className="sidebar-section-label sidebar-section-bottom">PREFERENCES</div>
        <nav className="sidebar-nav">
          <NavLink to="/settings" className={({ isActive }) => isActive ? "sidebar-link active" : "sidebar-link"}>
            <span className="sidebar-icon">⚙️</span><span>Settings</span>
          </NavLink>
        </nav>
        <div className="sidebar-spacer" />
        <div className="sidebar-workbook">
          <span className="workbook-mark">X</span>
          <span><strong>Workbook connected</strong><small>applications.xlsm</small></span>
          <i className="live-dot" />
        </div>
        <div className="sidebar-profile">
          <span className="profile-avatar">
            {auth.profilePicture ? <img alt="" src={auth.profilePicture} /> : (auth.username ?? "J").slice(0, 1).toUpperCase()}
          </span>
          <span className="profile-details"><strong>{auth.username}</strong><small>Local account</small></span>
          <button aria-label="Sign out" className="sidebar-signout" onClick={() => void signOut()} title="Sign out" type="button">↪</button>
        </div>
      </aside>

      <div className="workspace-main">
        <header className="workspace-topbar">
          <div className="workspace-title-group">
            <button
              aria-controls="workspace-sidebar"
              aria-expanded={!sidebarHidden}
              aria-label={sidebarHidden ? "Show navigation menu" : "Hide navigation menu"}
              className="topbar-icon-button sidebar-toggle"
              onClick={() => setSidebarHidden((hidden) => !hidden)}
              title={sidebarHidden ? "Show navigation menu" : "Hide navigation menu"}
              type="button"
            >
              <span aria-hidden="true">☰</span>
            </button>
            <div className="workspace-heading">
              <span>Workspace <i>/</i> {pageTitle(location.pathname)}</span>
              <h1>{pageTitle(location.pathname)}</h1>
            </div>
          </div>
          <div className="workspace-topbar-actions">
            <form className="global-search" onSubmit={submitSearch} role="search">
              <span aria-hidden="true">🔎</span>
              <input
                aria-label="Search applications"
                onChange={(event) => updateSearch(event.target.value)}
                placeholder="Search as you type…"
                value={search}
              />
              <kbd>LIVE</kbd>
            </form>
            <button
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              aria-pressed={theme === "dark"}
              className="topbar-icon-button"
              onClick={onToggleTheme}
              title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
              type="button"
            >
              {theme === "dark" ? "☼" : "◐"}
            </button>
            <span className="topbar-local-pill"><i className="live-dot" /> LOCAL</span>
          </div>
        </header>

        {error ? <div className="workspace-error" role="alert">{error}</div> : null}
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/overview" element={<DashboardPage />} />
          <Route path="/excel-applications" element={<ApplicationsPage />} />
          <Route path="/applications" element={<ApplicationsPage />} />
          <Route path="/application" element={<ApplicationsPage />} />
          <Route path="/jobbot" element={<JobBotPage />} />
          <Route path="/jobbot/terminal" element={<JobBotTerminalPage />} />
          <Route path="/jobbot/terminal/:id" element={<JobBotTerminalPage />} />
          <Route path="/jobbot/history" element={<JobBotHistoryPage />} />
            <Route path="/csv-application" element={<CSVProfile />} />
          <Route
            path="/settings"
            element={
              <SettingsPage
                onAuthChange={onAuthChange}
                profilePicture={auth.profilePicture}
                username={auth.username ?? ""}
              />
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        <footer className="app-footer">
          <span>JobBot runs locally · Workbook: <code>data/applications.xlsm</code></span>
          <span>Spring Boot workspace · Python bot workflows</span>
        </footer>
      </div>
    </div>
  );
}

export function App() {
  const [theme, setTheme] = useState<Theme>(storedTheme);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("jobbot-dashboard-theme", theme);
  }, [theme]);

  const toggleTheme = () => setTheme((current) => current === "dark" ? "light" : "dark");

  return (
    <BrowserRouter>
      <DocumentTitle />
      <AuthGate onToggleTheme={toggleTheme} theme={theme} />
    </BrowserRouter>
  );
}
