import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import {
  Cpu,
  ClipboardCheck,
  Image as ImageIcon,
  AlertTriangle,
  Eye,
  Upload,
  PlusSquare,
  BrainCircuit,
  FileText,
  History,
} from 'lucide-react';
import { api, getAuthMediaUrl } from '../services/api';
import { NoticeBanner, PageHeader, StatusBadge } from '../components/UI';

const PIE_COLORS: Record<string, string> = {
  no_anomaly_flagged: '#10b981',
  anomaly_flagged: '#f43f5e',
  pending_review: '#f59e0b',
  processing_failed: '#ef4444',
};

export const DashboardPage: React.FC = () => {
  const [granularity, setGranularity] = useState<'daily' | 'weekly' | 'monthly'>('daily');

  const { data, isLoading, error } = useQuery({
    queryKey: ['dashboard', granularity],
    queryFn: async () => (await api.get(`/dashboard/summary?granularity=${granularity}`)).data,
  });

  const m = data?.metrics || {};
  const cards = [
    { label: 'Registered Equipment', value: m.total_equipment ?? 0, icon: Cpu, accent: 'text-cyan-400' },
    { label: 'Total Inspections', value: m.total_inspections ?? 0, icon: ClipboardCheck, accent: 'text-blue-400' },
    { label: 'Images Stored', value: m.images_processed ?? 0, icon: ImageIcon, accent: 'text-indigo-400' },
    { label: 'Anomalies Flagged', value: m.anomalies_flagged ?? 0, icon: AlertTriangle, accent: 'text-rose-400' },
    { label: 'Requiring Review', value: m.inspections_requiring_review ?? 0, icon: Eye, accent: 'text-amber-400' },
    { label: 'Generated Reports', value: m.total_reports ?? 0, icon: FileText, accent: 'text-emerald-400' },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Engineering Operations Dashboard"
        subtitle="Live telemetry computed directly from stored equipment, inspection, processing, and anomaly records."
        actions={
          <>
            <Link to="/upload" className="ts-btn-primary">
              <Upload className="w-3.5 h-3.5" /> Upload Thermal Image
            </Link>
            <Link to="/inspections/new" className="ts-btn-secondary">
              <PlusSquare className="w-3.5 h-3.5" /> New Inspection
            </Link>
          </>
        }
      />

      {error && <NoticeBanner variant="error">Failed to load dashboard data from backend API.</NoticeBanner>}

      {/* Quick Actions */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-2.5">
        {[
          { to: '/equipment', label: 'Register Equipment', icon: Cpu },
          { to: '/upload', label: 'Upload Image', icon: Upload },
          { to: '/inspections/new', label: 'Start Inspection', icon: PlusSquare },
          { to: '/comparisons', label: 'Inspection History', icon: History },
          { to: '/ml', label: 'Model Laboratory', icon: BrainCircuit },
          { to: '/reports', label: 'Generate Reports', icon: FileText },
        ].map(({ to, label, icon: Icon }) => (
          <Link
            key={to}
            to={to}
            className="ts-card px-3 py-2.5 hover:border-cyan-500/50 transition-colors flex items-center gap-2 text-xs font-medium text-slate-200"
          >
            <Icon className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
            <span className="truncate">{label}</span>
          </Link>
        ))}
      </div>

      {/* Overview Metric Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
        {cards.map(({ label, value, icon: Icon, accent }) => (
          <div key={label} className="ts-card p-4">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-medium text-slate-400">{label}</span>
              <Icon className={`w-4 h-4 ${accent}`} />
            </div>
            <div className="text-2xl font-mono font-semibold text-slate-100 mt-2">
              {isLoading ? '—' : value}
            </div>
          </div>
        ))}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="ts-card p-4 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-100">Inspection Activity</h2>
              <p className="text-[11px] text-slate-400">Inspections recorded and anomalies flagged over time</p>
            </div>
            <div className="flex bg-navy-950 border border-navy-600 rounded-md p-0.5 text-[11px]">
              {(['daily', 'weekly', 'monthly'] as const).map((g) => (
                <button
                  key={g}
                  onClick={() => setGranularity(g)}
                  className={`px-2.5 py-1 rounded capitalize transition-colors ${
                    granularity === g ? 'bg-cyan-600 text-white' : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {g}
                </button>
              ))}
            </div>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.activity_series || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f3154" />
                <XAxis dataKey="period" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0b1220', borderColor: '#1f3154', fontSize: 12 }}
                />
                <Bar dataKey="inspections" name="Inspections" fill="#0ea5e9" radius={[3, 3, 0, 0]} />
                <Bar dataKey="anomalies_flagged" name="Anomalies Flagged" fill="#f43f5e" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="ts-card p-4">
          <h2 className="text-sm font-semibold text-slate-100">Workflow Status Distribution</h2>
          <p className="text-[11px] text-slate-400 mb-3">Screening states — not certified health diagnoses</p>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data?.status_distribution || []}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={45}
                  outerRadius={72}
                  paddingAngle={2}
                >
                  {(data?.status_distribution || []).map((entry: any) => (
                    <Cell key={entry.key} fill={PIE_COLORS[entry.key] || '#64748b'} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ backgroundColor: '#0b1220', borderColor: '#1f3154', fontSize: 12 }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="space-y-1.5 mt-2">
            {(data?.status_distribution || []).map((entry: any) => (
              <div key={entry.key} className="flex items-center justify-between text-xs">
                <div className="flex items-center gap-2 text-slate-300">
                  <span
                    className="w-2.5 h-2.5 rounded-sm"
                    style={{ backgroundColor: PIE_COLORS[entry.key] || '#64748b' }}
                  />
                  {entry.name}
                </div>
                <span className="font-mono text-slate-200">{entry.value}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Recent Inspections Table */}
      <div className="ts-card overflow-hidden">
        <div className="px-4 py-3 border-b border-navy-600/70 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-100">Recent Inspections</h2>
          <Link to="/inspections/new" className="text-xs text-cyan-400 hover:text-cyan-300">
            + Start new inspection
          </Link>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-navy-950/60 text-slate-400 uppercase text-[10px] tracking-wider">
              <tr>
                <th className="px-4 py-2.5">Thumb</th>
                <th className="px-4 py-2.5">Inspection ID</th>
                <th className="px-4 py-2.5">Equipment</th>
                <th className="px-4 py-2.5">Date</th>
                <th className="px-4 py-2.5">Processing</th>
                <th className="px-4 py-2.5">Anomaly Status</th>
                <th className="px-4 py-2.5">Engineer</th>
                <th className="px-4 py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-700/70">
              {(data?.recent_inspections || []).length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-500">
                    No inspections recorded yet. Register equipment and start your first inspection.
                  </td>
                </tr>
              ) : (
                (data?.recent_inspections || []).map((row: any) => (
                  <tr key={row.id} className="hover:bg-navy-800/50">
                    <td className="px-4 py-2">
                      {row.primary_image_id ? (
                        <img
                          src={getAuthMediaUrl(`/images/${row.primary_image_id}/file`)}
                          alt="thumb"
                          className="w-10 h-8 object-cover rounded border border-navy-600"
                        />
                      ) : (
                        <div className="w-10 h-8 rounded bg-navy-950 border border-navy-700 flex items-center justify-center text-[9px] text-slate-600">
                          N/A
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-2 font-mono text-cyan-300">{row.inspection_code}</td>
                    <td className="px-4 py-2 text-slate-200">{row.equipment_name}</td>
                    <td className="px-4 py-2 text-slate-400 font-mono">{row.inspection_date.slice(0, 10)}</td>
                    <td className="px-4 py-2"><StatusBadge status={row.processing_status} /></td>
                    <td className="px-4 py-2"><StatusBadge status={row.anomaly_status} /></td>
                    <td className="px-4 py-2 text-slate-300">{row.engineer_name}</td>
                    <td className="px-4 py-2 text-right">
                      <Link to={`/workspace/${row.id}`} className="text-cyan-400 hover:text-cyan-300 font-medium">
                        Open Workspace
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <NoticeBanner variant="warning">
        {data?.disclaimer ||
          'Workflow statuses indicate screening outcomes and do NOT represent certified equipment health diagnoses.'}
      </NoticeBanner>
    </div>
  );
};
