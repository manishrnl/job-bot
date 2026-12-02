import { useRef, useState } from "react";
import {
  changePassword,
  removeProfilePicture,
  stopLocalServices,
  updateProfilePicture,
} from "../api";
import { PasswordField } from "../components/PasswordField";
import { PageHeading } from "../components/PageHeading";

const PASSWORD_PATTERN = "[A-Za-z0-9@#$%!&*]+";
const MAX_PROFILE_PICTURE_BYTES = 1024 * 1024;

export function SettingsPage({ username, profilePicture, onAuthChange }) {
  const [error, setError] = useState("");
  const [accountError, setAccountError] = useState("");
  const [accountMessage, setAccountMessage] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingPassword, setSavingPassword] = useState(false);
  const [savingPicture, setSavingPicture] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [stopped, setStopped] = useState(false);
  const pictureInput = useRef(null);

  const updatePicture = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setAccountError("");
    setAccountMessage("");
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      setAccountError("Choose a PNG, JPEG, or WebP image.");
      return;
    }
    if (file.size > MAX_PROFILE_PICTURE_BYTES) {
      setAccountError("Profile pictures must be 1 MB or smaller.");
      return;
    }

    setSavingPicture(true);
    try {
      const imageDataUrl = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => typeof reader.result === "string"
          ? resolve(reader.result)
          : reject(new Error("Could not read the selected image."));
        reader.onerror = () => reject(new Error("Could not read the selected image."));
        reader.readAsDataURL(file);
      });
      onAuthChange(await updateProfilePicture(imageDataUrl));
      setAccountMessage("Profile picture updated.");
    } catch (reason) {
      setAccountError(reason instanceof Error ? reason.message : "Could not update your profile picture.");
    } finally {
      setSavingPicture(false);
    }
  };

  const removePicture = async () => {
    setSavingPicture(true);
    setAccountError("");
    setAccountMessage("");
    try {
      onAuthChange(await removeProfilePicture());
      setAccountMessage("Profile picture removed.");
    } catch (reason) {
      setAccountError(reason instanceof Error ? reason.message : "Could not remove your profile picture.");
    } finally {
      setSavingPicture(false);
    }
  };

  const savePassword = async (event) => {
    event.preventDefault();
    setAccountError("");
    setAccountMessage("");
    if (newPassword !== confirmPassword) {
      setAccountError("New password and confirmation do not match.");
      return;
    }

    setSavingPassword(true);
    try {
      await changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setAccountMessage("Password changed successfully.");
    } catch (reason) {
      setAccountError(reason instanceof Error ? reason.message : "Could not change your password.");
    } finally {
      setSavingPassword(false);
    }
  };

  const stop = async () => {
    if (!window.confirm("Stop the local JobBot dashboard and Python service? You can start them again with Start JobBot.cmd.")) return;
    setStopping(true);
    setError("");
    try {
      await stopLocalServices();
      setStopped(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not stop local services.");
    } finally {
      setStopping(false);
    }
  };

  return (
    <main className="settings-page">
      <PageHeading
        description="Manage your JobBot account, profile picture, and local services."
        eyebrow="WORKSPACE PREFERENCES"
        title="Settings"
      />
      <section className="interactive-card settings-card">
        <div className="settings-card-heading">
          <span className="settings-icon">◉</span>
          <div><h2>JobBot account</h2><p>Credentials stored in the configured PostgreSQL database</p></div>
        </div>
        {accountError ? <div className="inline-warning" role="alert">{accountError}</div> : null}
        {accountMessage ? <div className="success-banner" role="status">{accountMessage}</div> : null}
        <dl className="settings-detail-list">
          <div><dt>Signed in as</dt><dd>{username}</dd></div>
          <div><dt>Account storage</dt><dd><code>PostgreSQL</code> · configured with DATABASE_URL</dd></div>
          <div><dt>Dashboard access</dt><dd>Loopback only · 127.0.0.1</dd></div>
        </dl>
        <div className="profile-picture-editor">
          <div className="profile-picture-preview">
            {profilePicture ? <img alt="Profile" src={profilePicture} /> : username.slice(0, 1).toUpperCase()}
          </div>
          <div className="profile-picture-actions">
            <strong>Profile picture</strong>
            <small>PNG, JPEG, or WebP · up to 1 MB · stored in PostgreSQL</small>
            <input
              accept="image/png,image/jpeg,image/webp"
              className="visually-hidden"
              onChange={(event) => void updatePicture(event)}
              ref={pictureInput}
              type="file"
            />
            <div className="profile-picture-buttons">
              <button
                className="button button-secondary"
                disabled={savingPicture}
                onClick={() => pictureInput.current?.click()}
                type="button"
              >
                {savingPicture ? "Saving…" : "Upload picture"}
              </button>
              {profilePicture ? (
                <button
                  className="button button-secondary"
                  disabled={savingPicture}
                  onClick={() => void removePicture()}
                  type="button"
                >
                  Remove
                </button>
              ) : null}
            </div>
          </div>
        </div>
        <form className="auth-form settings-password-form" onSubmit={(event) => void savePassword(event)}>
          <h3>Change password</h3>
          <PasswordField
            autoComplete="current-password"
            maxLength={72}
            minLength={10}
            onChange={(event) => setCurrentPassword(event.target.value)}
            required
            label="Current password"
            value={currentPassword}
          />
          <PasswordField
            autoComplete="new-password"
            maxLength={72}
            minLength={10}
            onChange={(event) => setNewPassword(event.target.value)}
            pattern={PASSWORD_PATTERN}
            required
            label="New password"
            value={newPassword}
          />
          <PasswordField
            autoComplete="new-password"
            maxLength={72}
            minLength={10}
            onChange={(event) => setConfirmPassword(event.target.value)}
            pattern={PASSWORD_PATTERN}
            required
            label="Confirm new password"
            value={confirmPassword}
          />
          <small className="auth-password-hint">
            Use 10–72 characters containing only letters, numbers, or @#$%!&amp;*.
          </small>
          <button className="button button-primary auth-submit" disabled={savingPassword} type="submit">
            {savingPassword ? "Changing password…" : "Change password"}
          </button>
        </form>
      </section>
      <section className="interactive-card settings-card">
        <div className="settings-card-heading">
          <span className="settings-icon settings-icon-blue">⌘</span>
          <div>
            <h2>Connected services</h2>
            <p>The backend starts the Python API when needed and reuses it if it is already running.</p>
          </div>
        </div>
        <dl className="settings-detail-list">
          <div><dt>Excel workbook</dt><dd><code>data/applications.xlsm</code></dd></div>
          <div><dt>JobBot commands</dt><dd>Curated Python workflows only</dd></div>
          <div><dt>Frontend and backend</dt><dd>Local computer · PostgreSQL configured separately</dd></div>
        </dl>
        {error ? <div className="inline-warning" role="alert">{error}</div> : null}
        {stopped ? (
          <div className="success-banner" role="status">
            Shutdown requested. Restart the workspace with Start JobBot.cmd.
          </div>
        ) : (
          <>
            <p className="settings-footnote">
              Shutdown stops services started by this workspace; a Python API that was already running is left untouched.
            </p>
            <button className="button button-danger" disabled={stopping} onClick={() => void stop()} type="button">
              {stopping ? "Stopping services…" : "Stop local services"}
            </button>
          </>
        )}
      </section>
      <p className="settings-footnote">For first setup and troubleshooting, see the README in the project folder.</p>
    </main>
  );
}
