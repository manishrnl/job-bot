export function LoadingState({ label = "Loading application data…" }: { label?: string }) {
  return (
    <div className="state-card" role="status">
      <span className="loading-ring" />
      <span>{label}</span>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="state-card state-error" role="alert">
      <div>
        <strong>Could not load the dashboard</strong>
        <p>{message}</p>
      </div>
      <button className="button button-secondary" type="button" onClick={onRetry}>
        Retry
      </button>
    </div>
  );
}
