import { useState, type FormEvent } from 'react';
import { useAuth } from '../auth';
import { ApiError } from '../services/api';

export default function AuthScreen() {
  const { signIn, signUp, signInDemo } = useAuth();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === 'login') {
        await signIn(username.trim(), password);
      } else {
        await signUp(username.trim(), password);
      }
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Something went wrong. Try again.');
    } finally {
      setBusy(false);
    }
  }

  async function handleDemo() {
    setError(null);
    setDemoBusy(true);
    try {
      await signInDemo();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Could not start a demo workspace.');
    } finally {
      setDemoBusy(false);
    }
  }

  return (
    <div className="auth-screen">
      <div className="auth-card card">
        <div className="auth-brand">
          <span className="brand-mark" aria-hidden="true">QL</span>
          <div>
            <h1>QueryLab</h1>
            <p>Interactive SQLite workspace with guided exercises.</p>
          </div>
        </div>

        <button type="button" className="button primary auth-demo" onClick={handleDemo} disabled={demoBusy}>
          {demoBusy ? 'Starting…' : 'Try the demo workspace'}
        </button>
        <p className="auth-hint">Get an instant private workspace — no account needed.</p>

        <div className="auth-divider"><span>or</span></div>

        <div className="auth-tabs" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'login'}
            className={mode === 'login' ? 'active' : ''}
            onClick={() => { setMode('login'); setError(null); }}
          >
            Sign in
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'register'}
            className={mode === 'register' ? 'active' : ''}
            onClick={() => { setMode('register'); setError(null); }}
          >
            Create account
          </button>
        </div>

        <form onSubmit={handleSubmit} className="auth-form form-grid">
          <div className="field">
            <label htmlFor="auth-username">Username</label>
            <input
              id="auth-username"
              className="input"
              type="text"
              autoComplete="username"
              required
              minLength={3}
              maxLength={64}
              pattern="[A-Za-z0-9_.\-]+"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="auth-password">Password</label>
            <input
              id="auth-password"
              className="input"
              type="password"
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              required
              minLength={8}
              maxLength={128}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>
          {error && <p className="error-box auth-error" role="alert">{error}</p>}
          <button type="submit" className="button primary" disabled={busy}>
            {busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}
          </button>
        </form>
      </div>
    </div>
  );
}
