import React from 'react';

const STYLE_MAP: Record<string, string> = {
  completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  valid: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  no_anomaly_flagged: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  reviewed: 'bg-blue-500/15 text-blue-300 border-blue-500/30',
  closed: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
  uploaded: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
  processing: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
  running: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
  queued: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  pending_review: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  pending_upload: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
  not_analyzed: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
  anomaly_flagged: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  escalated: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  failed: 'bg-red-500/20 text-red-300 border-red-500/40',
  cancelled: 'bg-slate-600/20 text-slate-400 border-slate-500/30',
  synthetic_demo: 'bg-purple-500/15 text-purple-300 border-purple-500/30',
  radiometric: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  color_rendered: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
};

export const StatusBadge: React.FC<{ status?: string | null; className?: string }> = ({ status, className = '' }) => {
  const key = (status || 'unknown').toLowerCase();
  const styles = STYLE_MAP[key] || 'bg-slate-500/15 text-slate-300 border-slate-500/30';
  const label = (status || 'Unknown').replace(/_/g, ' ');
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded border text-[11px] font-medium capitalize tracking-wide whitespace-nowrap ${styles} ${className}`}>
      {label}
    </span>
  );
};

export const PageHeader: React.FC<{
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}> = ({ title, subtitle, actions }) => (
  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
    <div>
      <h1 className="text-xl font-semibold text-slate-100 tracking-tight">{title}</h1>
      {subtitle && <p className="text-xs text-slate-400 mt-1">{subtitle}</p>}
    </div>
    {actions && <div className="flex items-center gap-2 flex-wrap">{actions}</div>}
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  action?: React.ReactNode;
  icon?: React.ReactNode;
}> = ({ title, description, action, icon }) => (
  <div className="ts-card p-10 text-center flex flex-col items-center justify-center">
    {icon && <div className="text-slate-500 mb-3">{icon}</div>}
    <h3 className="text-sm font-medium text-slate-200">{title}</h3>
    <p className="text-xs text-slate-400 mt-1 max-w-md">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const NoticeBanner: React.FC<{
  variant?: 'info' | 'warning' | 'error';
  children: React.ReactNode;
}> = ({ variant = 'info', children }) => {
  const styles =
    variant === 'error'
      ? 'bg-red-950/50 border-red-500/40 text-red-200'
      : variant === 'warning'
      ? 'bg-amber-950/40 border-amber-500/35 text-amber-200'
      : 'bg-cyan-950/40 border-cyan-500/30 text-cyan-200';
  return <div className={`border rounded-md px-3.5 py-2.5 text-xs leading-relaxed ${styles}`}>{children}</div>;
};
