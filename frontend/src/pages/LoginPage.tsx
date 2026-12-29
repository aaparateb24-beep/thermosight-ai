import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Flame, Lock, Mail } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { extractErrorMessage } from '../services/api';
import { NoticeBanner } from '../components/UI';

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await login(email, password);
      navigate('/');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-navy-950 flex items-center justify-center p-4">
      <div className="w-full max-w-md ts-card p-7">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded-lg bg-cyan-600/20 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
            <Flame className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-slate-100">
              ThermoSight <span className="text-cyan-400">AI</span>
            </h1>
            <p className="text-xs text-slate-400">Thermal Inspection &amp; Engineering Intelligence</p>
          </div>
        </div>

        {error && (
          <div className="mb-4">
            <NoticeBanner variant="error">{error}</NoticeBanner>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="ts-label">Work Email</label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="ts-input pl-9"
                placeholder="engineer@thermosight-ai.com"
              />
            </div>
          </div>

          <div>
            <label className="ts-label">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="ts-input pl-9"
                placeholder="••••••••"
              />
            </div>
          </div>

          <button type="submit" disabled={loading} className="ts-btn-primary w-full">
            {loading ? 'Authenticating...' : 'Sign In'}
          </button>
        </form>

        <p className="text-xs text-slate-400 mt-5 text-center">
          No account yet?{' '}
          <Link to="/register" className="text-cyan-400 hover:text-cyan-300 font-medium">
            Create an engineering account
          </Link>
        </p>

        <div className="mt-6 pt-4 border-t border-navy-600/60 text-[11px] text-slate-500 text-center">
          Research &amp; decision-support prototype. Not certified fault diagnosis or clinical software.
        </div>
      </div>
    </div>
  );
};
