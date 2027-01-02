import { useEffect, useState } from "react";
import { authenticate, resetLocalAccount } from "../api";
import { PasswordField } from "../components/PasswordField";

const PASSWORD_PATTERN = "[A-Za-z0-9@#$%!&*]+";
const USERNAME_PATTERN =
  "(?:[A-Za-z0-9._\\-]{3,32}|[A-Za-z0-9._%+\\-]+@[A-Za-z0-9.\\-]+\\.[A-Za-z]{2,})";

export function AuthPage({ setupRequired, onAuthenticated }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [mode, setMode] = useState(setupRequired ? "signup" : "login");
  const [confirmation, setConfirmation] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setMode(setupRequired ? "signup" : "login");
  }, [setupRequired]);

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (mode === "forgot") {
        onAuthenticated(await resetLocalAccount(confirmation));
        return;
      }
      onAuthenticated(await authenticate(mode, username, password));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not complete the account request.");
    } finally {
      setBusy(false);
    }
  };

  const chooseMode = (nextMode) => {
    setMode(nextMode);
    setConfirmation("");
    setError("");
  };

  const isForgot = mode === "forgot";
  const isSignup = mode === "signup";

  return (
    <main className="auth-page">
      <section className="auth-card">
        <a className="auth-brand" href="/" aria-label="JobBot home">
          <span className="brand-mark">J</span>
          <span>JOBBOT <small>LOCAL WORKSPACE</small></span>
        </a>
        <span className="eyebrow">
          {isForgot ? "LOCAL ACCOUNT RECOVERY" : isSignup ? "FIRST-TIME SETUP" : "WELCOME BACK"}
        </span>
        <h1>
          {isForgot
            ? "Reset your local account"
            : isSignup
              ? "Create your local account"
              : "Sign in to JobBot"}
        </h1>
        <p>
          {isForgot
            ? "There is no email recovery for this account. Resetting deletes the account credentials; your jobs and workbook remain unchanged."
            : isSignup
              ? "Create your JobBot account. A BCrypt password hash is saved in the configured PostgreSQL database."
              : "Your local job-search workspace is ready when you are."}
        </p>
        <form className="auth-form" onSubmit={submit}>
          {isForgot ? (
            <label>
              Type RESET to confirm
              <input
                autoComplete="off"
                onChange={(event) => setConfirmation(event.target.value)}
                required
                value={confirmation}
              />
            </label>
          ) : (
            <>
              <label>
                Username or email
                <input
                  autoComplete="username"
                  maxLength={254}
                  minLength={3}
                  onChange={(event) => setUsername(event.target.value)}
                  pattern={USERNAME_PATTERN}
                  required
                  value={username}
                />
              </label>
              <PasswordField
                autoComplete={isSignup ? "new-password" : "current-password"}
                maxLength={72}
                minLength={10}
                onChange={(event) => setPassword(event.target.value)}
                pattern={isSignup ? PASSWORD_PATTERN : undefined}
                required
                label="Password"
                value={password}
              />
              {isSignup ? (
                <small className="auth-password-hint">
                  10–72 characters; letters, numbers, or @#$%!&amp;*.
                </small>
              ) : null}
            </>
          )}
          {error ? <div className="inline-error" role="alert">{error}</div> : null}
          {isForgot && confirmation === "RESET" ? (
            <div className="inline-warning" role="alert">
              This removes the local account and lets you create a new password. This cannot be undone.
            </div>
          ) : null}
          <button
            className={`button ${isForgot ? "button-danger" : "button-primary"} auth-submit`}
            disabled={busy || (isForgot && confirmation !== "RESET")}
            type="submit"
          >
            {busy
              ? "Please wait…"
              : isForgot
                ? "Delete account and reset"
                : isSignup
                  ? "Create local account"
                  : "Sign in"}
          </button>
        </form>
        <div className="auth-links-row">
          {isForgot ? (
            <button className="auth-text-button" onClick={() => chooseMode("login")} type="button">
              Back to sign in
            </button>
          ) : isSignup ? (
            <>
              <span>Already have an account?</span>
              <button className="auth-text-button" onClick={() => chooseMode("login")} type="button">
                Sign in
              </button>
            </>
          ) : (
            <>
              {setupRequired ? (
                <button className="auth-text-button" onClick={() => chooseMode("signup")} type="button">
                  Create account
                </button>
              ) : null}
              {!setupRequired ? (
                <button className="auth-text-button" onClick={() => chooseMode("forgot")} type="button">
                  Forgot password?
                </button>
              ) : null}
            </>
          )}
        </div>
        <div className="auth-local-note"><span className="live-dot" /> LOCAL APP · POSTGRES ACCOUNT STORAGE</div>
      </section>
    </main>
  );
}
