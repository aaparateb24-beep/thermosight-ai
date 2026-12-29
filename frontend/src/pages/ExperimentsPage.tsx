import React from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';
import { StopCircle } from 'lucide-react';
import { api } from '../services/api';
import { TrainingExperiment } from '../types';
import { PageHeader, StatusBadge, NoticeBanner } from '../components/UI';

export const ExperimentsPage: React.FC = () => {
  const qc = useQueryClient();
  const { data: experiments = [] } = useQuery<TrainingExperiment[]>({
    queryKey: ['experiments'],
    queryFn: async () => (await api.get('/ml/experiments')).data,
    refetchInterval: (q) =>
      (q.state.data || []).some((e) => e.status === 'running' || e.status === 'queued') ? 2000 : false,
  });

  const cancelMutation = useMutation({
    mutationFn: async (id: string) => api.post(`/ml/experiments/${id}/cancel`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['experiments'] }),
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title="Training Experiments & Logs"
        subtitle="Monitor live training progress, loss curves, execution logs, duration, and cancel running jobs safely."
      />

      {experiments.length === 0 ? (
        <div className="ts-card p-8 text-center text-xs text-slate-500">
          No training experiments yet. Start a training run from the Model Laboratory.
        </div>
      ) : (
        <div className="space-y-4">
          {experiments.map((exp) => (
            <div key={exp.id} className="ts-card p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-slate-100">{exp.name}</h3>
                  <p className="text-[11px] font-mono text-slate-400">
                    {exp.model_type} · dataset: {exp.dataset_name || '—'} · duration: {exp.duration_seconds != null ? `${exp.duration_seconds}s` : 'running'}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={exp.status} />
                  {(exp.status === 'running' || exp.status === 'queued') && (
                    <button onClick={() => cancelMutation.mutate(exp.id)} className="ts-btn-danger">
                      <StopCircle className="w-3.5 h-3.5" /> Cancel
                    </button>
                  )}
                </div>
              </div>

              <div className="h-2 bg-navy-950 rounded-full overflow-hidden border border-navy-700">
                <div className="h-full bg-cyan-500 transition-all" style={{ width: `${exp.progress_pct}%` }} />
              </div>

              {exp.error_message && <NoticeBanner variant="error">{exp.error_message}</NoticeBanner>}

              {exp.history && exp.history.length > 1 && (
                <div className="h-44">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={exp.history}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1f3154" />
                      <XAxis dataKey="epoch" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                      <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                      <Tooltip contentStyle={{ backgroundColor: '#0b1220', borderColor: '#1f3154', fontSize: 11 }} />
                      <Line type="monotone" dataKey="train_loss" name="Train Loss" stroke="#06b6d4" strokeWidth={2} />
                      <Line type="monotone" dataKey="val_loss" name="Val Loss" stroke="#f59e0b" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}

              {exp.logs && (
                <pre className="bg-navy-950 border border-navy-700 rounded p-3 text-[11px] font-mono text-slate-300 max-h-40 overflow-y-auto whitespace-pre-wrap">
                  {exp.logs}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
