import React, { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { useAuth } from '../context/AuthContext';
import { api, extractErrorMessage } from '../services/api';
import { NoticeBanner, PageHeader, StatusBadge } from '../components/UI';

export const ProfilePage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [department, setDepartment] = useState(user?.department || '');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const saveMutation = useMutation({
    mutationFn: async () => api.put('/auth/me', { full_name: fullName, department }),
    onSuccess: async () => {
      await refreshUser();
      setMsg('Profile updated successfully.');
      setErr('');
    },
    onError: (e) => setErr(extractErrorMessage(e)),
  });

  return (
    <div className="max-w-xl space-y-5">
      <PageHeader title="User Profile" subtitle="Manage your account details and inspect your assigned role." />
      {msg && <NoticeBanner variant="info">{msg}</NoticeBanner>}
      {err && <NoticeBanner variant="error">{err}</NoticeBanner>}

      <div className="ts-card p-6 space-y-4">
        <div className="flex items-center justify-between border-b border-navy-700 pb-3">
          <div>
            <div className="text-sm font-semibold text-slate-100">{user?.full_name}</div>
            <div className="text-xs font-mono text-slate-400">{user?.email}</div>
          </div>
          <StatusBadge status={user?.role} />
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            saveMutation.mutate();
          }}
          className="space-y-3"
        >
          <div>
            <label className="ts-label">Full Name</label>
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} className="ts-input" required />
          </div>
          <div>
            <label className="ts-label">Department</label>
            <input value={department} onChange={(e) => setDepartment(e.target.value)} className="ts-input" />
          </div>
          <button type="submit" disabled={saveMutation.isPending} className="ts-btn-primary">
            {saveMutation.isPending ? 'Saving...' : 'Update Profile'}
          </button>
        </form>
      </div>
    </div>
  );
};
