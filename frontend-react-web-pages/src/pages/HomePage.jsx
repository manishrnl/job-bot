import { Link } from "react-router-dom";

const FEATURES = [
  {
    icon: "📊",
    title: "See your progress",
    description: "Track application totals, recent activity, fit scores, and status health from the Overview.",
    tone: "blue",
  },
  {
    icon: "🗂️",
    title: "Keep everything organized",
    description: "Search the workbook, open job and resume links, and update application statuses in one place.",
    tone: "violet",
  },
  {
    icon: "🤖",
    title: "Run your workflow",
    description: "Start familiar JobBot tasks in your browser. Leave search options blank to use your saved settings.",
    tone: "green",
  },
];

export function HomePage() {
  return (
    <main className="home-main">
      <section className="home-hero interactive-card">
        <div className="home-hero-copy">
          <span className="eyebrow">✨ YOUR JOB SEARCH, ALL IN ONE PLACE</span>
          <h1>Make your next move with confidence.</h1>
          <p>
            Welcome to your JobBot workspace. See your application progress, keep your
            workbook up to date, and launch the workflows you already know.
          </p>
          <div className="home-hero-actions">
            <Link className="button button-primary" to="/overview">
              📊 View dashboard <span aria-hidden="true">↗</span>
            </Link>
            <Link className="button button-secondary" to="/jobbot">
              🤖 Run a workflow
            </Link>
            <Link className="button button-secondary" to="/excel-applications">
              🗂️ Browse applications
            </Link>
          </div>
          <div className="home-hero-trust">
            <span><i className="legend-dot dot-green" /> Runs on this computer</span>
            <span>📄 Workbook: <code>data/applications.xlsm</code></span>
          </div>
        </div>

        <div className="home-preview" aria-label="Dashboard workflow preview">
          <div className="home-preview-top">
            <span className="home-preview-mark">J</span>
            <div>
              <strong>YOUR APPLICATION WORKSPACE</strong>
              <span>One clear view of your search</span>
            </div>
            <span className="home-preview-live"><i className="legend-dot dot-green" /> READY</span>
          </div>
          <div className="home-preview-file">
            <span className="home-file-icon" aria-hidden="true">XLSM</span>
            <div>
              <strong>applications.xlsm</strong>
              <span>Your local workbook · data folder</span>
            </div>
            <span className="home-file-check" aria-hidden="true">✓</span>
          </div>
          <div className="home-preview-flow" aria-label="Dashboard features">
            <div><span>01</span><strong>📈 Review</strong><small>See your progress</small></div>
            <i aria-hidden="true">→</i>
            <div><span>02</span><strong>🔎 Explore</strong><small>Find your next role</small></div>
            <i aria-hidden="true">→</i>
            <div><span>03</span><strong>✅ Update</strong><small>Keep it current</small></div>
          </div>
          <p className="home-preview-foot">
            Your workbook stays local. Account data is stored in the configured PostgreSQL database.
          </p>
        </div>
      </section>

      <section className="home-section">
        <div className="home-section-heading">
          <div>
            <span className="eyebrow">BUILT AROUND YOUR ROUTINE</span>
            <h2>A calmer way to manage your job search 🌱</h2>
          </div>
          <p>Go from a quick progress check to your next action without opening a terminal.</p>
        </div>
        <div className="home-feature-grid">
          {FEATURES.map((feature) => (
            <article className="interactive-card home-feature-card" key={feature.title}>
              <span className={`home-feature-icon tone-${feature.tone}`} aria-hidden="true">
                {feature.icon}
              </span>
              <h3>{feature.title}</h3>
              <p>{feature.description}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="home-details-grid">
        <article className="interactive-card home-detail-card">
          <span className="eyebrow">📄 THE DATA SOURCE</span>
          <h2>Your applications, at a glance</h2>
          <p>
            The dashboard reads <code>data/applications.xlsm</code> on this computer.
            Browse every record, open job and resume links, and update statuses from the
            Applications page.
          </p>
          <Link className="home-inline-link" to="/excel-applications">
            Explore your applications <span aria-hidden="true">→</span>
          </Link>
        </article>
        <article className="interactive-card home-detail-card home-privacy-card">
          <span className="eyebrow">🔒 LOCAL WORKSPACE</span>
          <h2>Your data, clearly handled</h2>
          <p>
            The dashboard and workbook API run on localhost. Workbook data stays in your
            local file; account data goes to the PostgreSQL database configured for JobBot.
          </p>
          <div className="home-privacy-note">
            <span aria-hidden="true">✓</span> You stay in control of each workflow.
          </div>
        </article>
      </section>
    </main>
  );
}
