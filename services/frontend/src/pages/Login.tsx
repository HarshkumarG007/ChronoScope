import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, EyeOff, Shield, AlertCircle } from 'lucide-react';
import { login } from '../api/client';
import { useAuthStore } from '../store/authStore';

/** Login page — JWT email+password auth. */
export default function Login() {
  const navigate = useNavigate();
  const setToken = useAuthStore((s) => s.setToken);

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPass, setShowPass] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const { access_token } = await login(email, password);
      setToken(access_token);
      navigate('/', { replace: true });
    } catch {
      setError('Invalid email or password. Please try again.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex">
      {/* ── Left: Brand panel ─────────────────────────────────── */}
      <div className="hidden lg:flex lg:w-1/2 flex-col justify-between p-12 bg-surface-raised border-r border-border-subtle">
        <div>
          <div className="flex items-center gap-3 mb-2">
            <Shield size={28} className="text-accent-cyan" />
            <span className="text-2xl font-bold tracking-tight text-white">Chronoscope</span>
          </div>
          <p className="text-xs font-mono text-gray-500 uppercase tracking-widest">
            Temporal Forensics Platform
          </p>
        </div>

        <div className="space-y-8">
          {[
            {
              label: 'Temporal Knowledge Graph',
              desc: 'Track how claims mutate across sources and time with bi-temporal graph modeling.',
            },
            {
              label: 'Multi-Agent Pipeline',
              desc: 'Six coordinated AI agents detect deepfakes, extract claims, correlate evidence, and produce cited reports.',
            },
            {
              label: 'Fully Local & Private',
              desc: 'All inference runs on your hardware. No evidence ever leaves your environment.',
            },
          ].map(({ label, desc }) => (
            <div key={label} className="flex gap-4">
              <div className="mt-1 w-1.5 h-1.5 rounded-full bg-accent-cyan shrink-0" />
              <div>
                <p className="text-sm font-semibold text-white mb-1">{label}</p>
                <p className="text-sm text-gray-500">{desc}</p>
              </div>
            </div>
          ))}
        </div>

        <p className="text-xs text-gray-600 font-mono">
          "See how a story became a lie, one timestamp at a time."
        </p>
      </div>

      {/* ── Right: Login form ─────────────────────────────────── */}
      <div className="flex-1 flex items-center justify-center p-8">
        <div className="w-full max-w-sm">
          {/* Mobile logo */}
          <div className="flex items-center gap-2 mb-8 lg:hidden">
            <Shield size={22} className="text-accent-cyan" />
            <span className="text-xl font-bold text-white">Chronoscope</span>
          </div>

          <h2 className="text-xl font-bold text-white mb-1">Sign in</h2>
          <p className="text-sm text-gray-500 mb-8">Enter your analyst credentials to continue.</p>

          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Email */}
            <div>
              <label htmlFor="email" className="block text-xs text-gray-400 mb-1.5 font-medium">
                Email address
              </label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                required
                className="input"
                placeholder="analyst@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>

            {/* Password */}
            <div>
              <label htmlFor="password" className="block text-xs text-gray-400 mb-1.5 font-medium">
                Password
              </label>
              <div className="relative">
                <input
                  id="password"
                  type={showPass ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  className="input pr-10"
                  placeholder="••••••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <button
                  type="button"
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-500 hover:text-gray-300 transition-colors"
                  onClick={() => setShowPass((v) => !v)}
                  tabIndex={-1}
                  aria-label={showPass ? 'Hide password' : 'Show password'}
                >
                  {showPass ? <EyeOff size={14} /> : <Eye size={14} />}
                </button>
              </div>
            </div>

            {/* Error */}
            {error && (
              <div id="login-error" className="flex items-start gap-2 p-3 rounded-lg bg-red-900/20 border border-accent-red/30 text-accent-red text-sm">
                <AlertCircle size={14} className="mt-0.5 shrink-0" />
                {error}
              </div>
            )}

            {/* Submit */}
            <button
              id="login-submit"
              type="submit"
              className="btn-primary w-full justify-center py-2.5 mt-2"
              disabled={loading}
            >
              {loading ? (
                <span className="flex items-center gap-2">
                  <span className="w-3.5 h-3.5 border border-white/30 border-t-white rounded-full animate-spin" />
                  Signing in…
                </span>
              ) : (
                'Sign in'
              )}
            </button>
          </form>

          <p className="mt-8 text-center text-xs text-gray-600">
            Access is restricted to authorised analysts.<br />
            Contact your <span className="text-gray-400">case_admin</span> to register an account.
          </p>
        </div>
      </div>
    </div>
  );
}
