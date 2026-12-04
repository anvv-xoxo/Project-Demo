import { useState } from "react";
import { useAuth } from "./AuthContext";

export default function LoginPage() {
  const { login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [passwordVisible, setPasswordVisible] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await login(username.trim(), password);
    } catch (reason: unknown) {
      setError(
        reason instanceof TypeError
          ? "Unable to reach NetPulse. Check the service connection and try again."
          : "Sign-in failed. Check your username and password and try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-shell">
      <section className="login-visual" aria-label="NetPulse network monitoring">
        <div className="login-brand">
          <span className="login-brand-mark" aria-hidden="true"><i /><i /><i /></span>
          <span>NetPulse</span>
        </div>
        <div className="login-visual-copy">
          <p className="login-eyebrow">NETWORK OPERATIONS</p>
          <h1>Visibility starts with a secure connection.</h1>
          <p>Monitor device health and investigate network alerts from one workspace.</p>
        </div>
        <div className="login-visual-footer">NETPULSE · SECURE OPERATIONS CONSOLE</div>
      </section>

      <section className="login-panel" aria-labelledby="login-title">
        <div className="login-form-wrap">
          <p className="login-kicker">ACCOUNT ACCESS</p>
          <h2 id="login-title">Sign in to NetPulse</h2>
          <p className="login-subtitle">Use your assigned network operations account.</p>
          <form className="login-form" onSubmit={submit}>
            <label>
              <span>Username</span>
              <input
                autoComplete="username"
                autoFocus
                name="username"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                required
                maxLength={80}
                disabled={submitting}
              />
            </label>
            <label>
              <span>Password</span>
              <span className="login-password-field">
                <input
                  autoComplete="current-password"
                  name="password"
                  type={passwordVisible ? "text" : "password"}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                  maxLength={256}
                  disabled={submitting}
                />
                <button
                  type="button"
                  className="password-toggle"
                  aria-label={passwordVisible ? "Hide password" : "Show password"}
                  aria-pressed={passwordVisible}
                  onClick={() => setPasswordVisible((visible) => !visible)}
                >
                  {passwordVisible ? "Hide" : "Show"}
                </button>
              </span>
            </label>
            {error && <p className="login-error" role="alert">{error}</p>}
            <button type="submit" className="login-submit" disabled={submitting}>
              {submitting ? "Signing in…" : "Sign in"}
            </button>
          </form>
          <p className="login-security-note">Your session is held in memory and ends when you sign out or refresh.</p>
        </div>
        <footer className="login-footer">NetPulse <span>·</span> Network visibility at a glance</footer>
      </section>
    </main>
  );
}