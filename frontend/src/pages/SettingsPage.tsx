import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../services/api';
import { NoticeBanner, PageHeader } from '../components/UI';

export const SettingsPage: React.FC = () => {
  const { data: status } = useQuery({
    queryKey: ['system-status'],
    queryFn: async () => (await api.get('/users/system-status')).data,
  });

  return (
    <div className="max-w-3xl space-y-5">
      <PageHeader
        title="Platform Settings & Diagnostics"
        subtitle="Runtime environment, storage, ML compute backend, and LLM provider status."
      />

      <div className="ts-card p-5 space-y-2.5 text-xs font-mono">
        {status ? (
          Object.entries(status).map(([k, v]) => (
            <div key={k} className="flex justify-between gap-4 border-b border-navy-700/60 pb-2">
              <span className="text-slate-400">{k}</span>
              <span className="text-cyan-300 text-right">{String(v)}</span>
            </div>
          ))
        ) : (
          <div className="text-slate-500">Loading runtime status...</div>
        )}
      </div>

      <NoticeBanner variant="info">
        API keys (LLM_API_KEY, SECRET_KEY) and database credentials are configured exclusively via backend environment
        variables (<code>.env</code>). They are never exposed to the browser or committed to source control.
      </NoticeBanner>
    </div>
  );
};
