import { ArrowRight, Eye, EyeOff, ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useAuth } from "./AuthContext";
import { ApiError } from "./services/api";

export function LoginPage() {
  const { signIn, sessionMessage } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!username.trim() || !password) {
      setError("Enter your username and password.");
      return;
    }
    setIsSubmitting(true);
    setError("");
    try {
      await signIn(username, password);
    } catch (caught) {
      if (caught instanceof DOMException && caught.name === "AbortError") return;
      setError(caught instanceof ApiError && (caught.status === 401 || caught.status === 422)
        ? "Unable to sign in. Check your username and password."
        : "Unable to sign in right now. Please try again.");
    } finally {
      setPassword("");
      setIsSubmitting(false);
    }
  }

  return (
    <main className="login-page">
      <div className="login-shell">
        <div className="login-brand">
          <span className="login-brand-mark" aria-hidden="true">NP</span>
          <span><strong>NetPulse</strong><small>Network Monitoring Dashboard</small></span>
        </div>
        <section className="login-panel" aria-labelledby="login-title">
          <div className="login-panel-topline"><span>SECURE ACCESS</span><ShieldCheck size={18} aria-hidden="true" /></div>
          <h1 id="login-title">Sign in to NetPulse</h1>
          <p className="login-subtitle">Network operations, in view.</p>
          <form onSubmit={handleSubmit}>
            <label className="login-field" htmlFor="login-username">
              <span>Username</span>
              <input id="login-username" name="username" autoComplete="username" value={username} onChange={(event) => setUsername(event.target.value)} disabled={isSubmitting} required />
            </label>
            <div className="login-field">
              <label htmlFor="login-password">Password</label>
              <span className="password-control">
                <input id="login-password" name="password" type={showPassword ? "text" : "password"} autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} disabled={isSubmitting} required />
                <button type="button" className="password-toggle" onClick={() => setShowPassword((current) => !current)} aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword} title={showPassword ? "Hide password" : "Show password"} disabled={isSubmitting}>
                  {showPassword ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
                </button>
              </span>
            </div>
            {(error || sessionMessage) && <p className="login-error" role="alert">{error || sessionMessage}</p>}
            <button className="login-submit" type="submit" disabled={isSubmitting}>
              {isSubmitting ? <><span className="login-spinner" />Signing in...</> : <>Sign in <ArrowRight size={17} aria-hidden="true" /></>}
            </button>
          </form>
        </section>
        <div className="login-footer"><span>NETPULSE / NETWORK OPERATIONS</span><span>SECURE SESSION</span></div>
      </div>
    </main>
  );
}