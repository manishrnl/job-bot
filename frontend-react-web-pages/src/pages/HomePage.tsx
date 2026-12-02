import { Link } from "react-router-dom";

const FEATURES = [
  {
    icon: "01",
    title: "See the full pipeline",
    description:
      "Review application totals, recent activity, fit scores, and status health from the Overview.",
    tone: "blue",
  },
  {
    icon: "02",
    title: "Work with every record",
    description:
      "Search and filter the complete workbook, open job and resume links, and update a job status.",
    tone: "violet",
  },
  {
    icon: "03",
    title: "Keep your workflow local",
    description:
      "The dashboard talks to a loopback-only service and reads the workbook on this computer.",
    tone: "green",
  },
];

export function HomePage() {
  return (
    <main className="home-main">
      <section className="home-hero interactive-card">
        <div className="home-hero-copy">
          <span className="eyebrow">JOBBOT · LOCAL APPLICATION WORKSPACE</span>
          <h1>Your job search, clearly in view.</h1>
          <p>
            A private browser workspace for understanding your application pipeline and working
            directly with the records in your Excel tracker.
          </p>
          <div className="home-hero-actions">
            <Link className="button button-primary" to="/overview">Open overview <span aria-hidden="true">↗</span></Link>
            <Link className="button button-secondary" to="/applications">Browse applications</Link>
          </div>
          <div className="home-hero-trust">
            <span><i className="legend-dot dot-green" /> Runs on this computer</span>
            <span>Source: <code>data/applications.xlsm</code></span>
          </div>
        </div>

        <div className="home-preview" aria-label="Dashboard workflow preview">
          <div className="home-preview-top">
            <span className="home-preview-mark">J</span>
            <div>
              <strong>APPLICATION WORKSPACE</strong>
              <span>Local workbook source</span>
            </div>
            <span className="home-preview-live"><i className="legend-dot dot-green" /> LOCAL</span>
          </div>
          <div className="home-preview-file">
            <span className="home-file-icon" aria-hidden="true">XLSM</span>
            <div>
              <strong>applications.xlsm</strong>
              <span>Expected workbook · data folder</span>
            </div>
            <span className="home-file-check" aria-hidden="true">✓</span>
          </div>
          <div className="home-preview-flow" aria-label="Dashboard features">
            <div><span>01</span><strong>Understand</strong><small>Overview metrics</small></div>
            <i aria-hidden="true">→</i>
            <div><span>02</span><strong>Explore</strong><small>All applications</small></div>
            <i aria-hidden="true">→</i>
            <div><span>03</span><strong>Update</strong><small>Status in workbook</small></div>
          </div>
          <p className="home-preview-foot">Your existing job-bot workflow stays separate and unchanged.</p>
        </div>
      </section>

      <section className="home-section">
        <div className="home-section-heading">
          <div>
            <span className="eyebrow">MADE FOR YOUR WORKFLOW</span>
            <h2>Everything you need to stay on top of applications</h2>
          </div>
          <p>Move from a quick status check to a specific record without opening Excel.</p>
        </div>
        <div className="home-feature-grid">
          {FEATURES.map((feature) => (
            <article className="interactive-card home-feature-card" key={feature.title}>
              <span className={`home-feature-icon tone-${feature.tone}`}>{feature.icon}</span>
              <h3>{feature.title}</h3>
              <p>{feature.description}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="home-details-grid">
        <article className="interactive-card home-detail-card">
          <span className="eyebrow">THE DATA SOURCE</span>
          <h2>One workbook, read directly</h2>
          <p>
            The browser reads <code>data/applications.xlsm</code> on this computer. The Applications
            page shows every row and column, with resizable columns, navigable links, and status
            editing.
          </p>
          <Link className="home-inline-link" to="/applications">Explore your application records <span aria-hidden="true">→</span></Link>
        </article>
        <article className="interactive-card home-detail-card home-privacy-card">
          <span className="eyebrow">LOCAL BY DESIGN</span>
          <h2>Your data stays on this PC</h2>
          <p>
            The dashboard service binds to localhost and does not send workbook data to a hosted
            service. It does not launch Excel or run workbook macros.
          </p>
          <div className="home-privacy-note"><span aria-hidden="true">⌂</span> Status edits write to the workbook only.</div>
        </article>
      </section>
    </main>
  );
}
