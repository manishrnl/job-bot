import { useEffect, useState } from "react";
import {
  BrowserRouter,
  Link,
  NavLink,
  Navigate,
  Route,
  Routes,
} from "react-router-dom";
import { ApplicationsPage } from "./pages/ApplicationsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { HomePage } from "./pages/HomePage";

export type Theme = "light" | "dark";

function storedTheme(): Theme {
  return localStorage.getItem("jobbot-dashboard-theme") === "light" ? "light" : "dark";
}

function Header({ theme, onToggle }: { theme: Theme; onToggle: () => void }) {
  return (
    <header className="topbar">
      <div className="topbar-left">
        <Link className="brand-link" to="/" aria-label="Job Application Command Center home">
          <span className="brand-mark" aria-hidden="true">J</span>
          <span className="brand-title">JOB APPLICATION COMMAND CENTER</span>
        </Link>
        <span className="brand-sub">Local Excel dashboard</span>
      </div>
      <div className="topbar-actions">
        <nav className="main-nav" aria-label="Main navigation">
          <NavLink to="/" end className={({ isActive }) => isActive ? "nav-link active" : "nav-link"}>
            Home
          </NavLink>
          <NavLink to="/overview" className={({ isActive }) => isActive ? "nav-link active" : "nav-link"}>
            Overview
          </NavLink>
          <NavLink to="/applications" className={({ isActive }) => isActive ? "nav-link active" : "nav-link"}>
            Applications
          </NavLink>
        </nav>
        <span className="live-indicator">
          <span className="live-dot" />
          LOCAL
        </span>
        <button
          type="button"
          className="theme-toggle"
          onClick={onToggle}
          aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
          aria-pressed={theme === "dark"}
        >
          <span className="theme-label">{theme === "dark" ? "DARK MODE" : "LIGHT MODE"}</span>
          <span className="toggle-pill" aria-hidden="true">
            <span className="toggle-knob" />
          </span>
        </button>
      </div>
    </header>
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
      <div className="dashboard-container">
        <Header theme={theme} onToggle={toggleTheme} />
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/overview" element={<DashboardPage />} />
          <Route path="/applications" element={<ApplicationsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        <footer className="app-footer">
          <span>Reads and updates <code>data/applications.xlsm</code> on this computer.</span>
          <span>No Excel process or macros are used by the browser dashboard.</span>
        </footer>
      </div>
    </BrowserRouter>
  );
}
