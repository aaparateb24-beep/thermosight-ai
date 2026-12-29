import React from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';
import { ArrowLeft, PlusSquare, FileText, Download } from 'lucide-react';
import { api, getAuthMediaUrl } from '../services/api';
import { PageHeader, StatusBadge, NoticeBanner } from '../components/UI';

export const EquipmentDetailsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { data, isLoading, error } = useQuery({
    queryKey: ['equipment-details', id],
    queryFn: async () => (await api.get(`/equipment/${id}/details`)).data,
    enabled: !!id,
  });

  if (isLoading) return <div className="ts-card p-8 text-xs text-slate-400">Loading equipment details...</div>;
  if (error || !data) return <NoticeBanner variant="error">Equipment record not found.</NoticeBanner>;

  const eq = data.equipment;
  return (
    <div className="space-y-6">
      <PageHeader
        title={`${eq.name} (${eq.asset_tag})`}
        subtitle={`${eq.category.replace(/_/g, ' ')} • ${eq.location}`}
        actions={
          <>
            <Link to="/equipment" className="ts-btn-secondary">
              <ArrowLeft className="w-3.5 h-3.5" /> Back
            </Link>
            <Link to={`/inspections/new?equipment_id=${eq.id}`} className="ts-btn-primary">
              <PlusSquare className="w-3.5 h-3.5" /> New Inspection
            </Link>
          </>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="ts-card p-4 space-y-2.5 text-xs">
          <h2 className="text-sm font-semibold text-slate-100 mb-2">Asset Metadata</h2>
          {[
            ['Asset Tag', eq.asset_tag],
            ['Category', eq.category.replace(/_/g, ' ')],
            ['Manufacturer', eq.manufacturer || '—'],
            ['Model Number', eq.model_number || '—'],
            ['Location', eq.location],
            ['Installation Date', eq.installation_date || '—'],
            ['Frequency', eq.inspection_frequency || '—'],
            ['Assigned Engineer', eq.assigned_engineer_name || '—'],
          ].map(([k, v]) => (
            <div key={k} className="flex justify-between gap-3 border-b border-navy-700/60 pb-1.5">
              <span className="text-slate-400">{k}</span>
              <span className="text-slate-200 font-mono text-right">{v}</span>
            </div>
          ))}
          {eq.description && <p className="text-slate-300 pt-2">{eq.description}</p>}
        </div>

        <div className="ts-card p-4 lg:col-span-2">
          <h2 className="text-sm font-semibold text-slate-100 mb-1">Historical Anomaly Score Trend</h2>
          <p className="text-[11px] text-slate-400 mb-3">
            Relative anomaly scores (NOT fault probabilities). Compare only runs using the same model version.
          </p>
          {(data.anomaly_trend || []).length === 0 ? (
            <div className="h-48 flex items-center justify-center text-xs text-slate-500">
              No anomaly model runs recorded for this equipment yet.
            </div>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.anomaly_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1f3154" />
                  <XAxis dataKey="inspection_code" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <Tooltip contentStyle={{ backgroundColor: '#0b1220', borderColor: '#1f3154', fontSize: 12 }} />
                  <Line type="monotone" dataKey="anomaly_score" name="Anomaly Score" stroke="#06b6d4" strokeWidth={2} />
                  <Line type="monotone" dataKey="threshold" name="Threshold" stroke="#f59e0b" strokeDasharray="4 4" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Inspection Timeline */}
      <div className="ts-card overflow-x-auto">
        <div className="px-4 py-3 border-b border-navy-600/70">
          <h2 className="text-sm font-semibold text-slate-100">Inspection History ({data.inspections.length})</h2>
        </div>
        <table className="w-full text-xs text-left">
          <thead className="bg-navy-950/60 text-slate-400 uppercase text-[10px]">
            <tr>
              <th className="px-4 py-2.5">Code</th>
              <th className="px-4 py-2.5">Date</th>
              <th className="px-4 py-2.5">Processing</th>
              <th className="px-4 py-2.5">Anomaly Status</th>
              <th className="px-4 py-2.5">Review</th>
              <th className="px-4 py-2.5">Latest Score</th>
              <th className="px-4 py-2.5 text-right">Open</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-navy-700/70">
            {data.inspections.length === 0 ? (
              <tr><td colSpan={7} className="px-4 py-6 text-center text-slate-500">No inspections yet.</td></tr>
            ) : (
              data.inspections.map((insp: any) => (
                <tr key={insp.id} className="hover:bg-navy-800/40">
                  <td className="px-4 py-2 font-mono text-cyan-300">{insp.inspection_code}</td>
                  <td className="px-4 py-2 font-mono text-slate-400">{insp.inspection_date.slice(0, 10)}</td>
                  <td className="px-4 py-2"><StatusBadge status={insp.processing_status} /></td>
                  <td className="px-4 py-2"><StatusBadge status={insp.anomaly_status} /></td>
                  <td className="px-4 py-2"><StatusBadge status={insp.review_status} /></td>
                  <td className="px-4 py-2 font-mono">{insp.anomaly_score ?? '—'}</td>
                  <td className="px-4 py-2 text-right">
                    <Link to={`/workspace/${insp.id}`} className="text-cyan-400 hover:underline">Workspace</Link>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Images & Reports */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="ts-card p-4">
          <h2 className="text-sm font-semibold text-slate-100 mb-3">Uploaded Thermal Images</h2>
          {(data.images || []).length === 0 ? (
            <p className="text-xs text-slate-500">No thermal images uploaded yet.</p>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
              {data.images.map((im: any) => (
                <Link key={im.id} to={`/workspace/${im.inspection_id}`} className="block border border-navy-600 rounded overflow-hidden hover:border-cyan-500">
                  <img
                    src={getAuthMediaUrl(`/images/${im.id}/file`)}
                    alt={im.original_filename}
                    className="w-full h-24 object-cover"
                  />
                  <div className="p-1.5 bg-navy-950 text-[10px] truncate text-slate-300">{im.original_filename}</div>
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="ts-card p-4">
          <h2 className="text-sm font-semibold text-slate-100 mb-3">Generated Reports</h2>
          {(data.reports || []).length === 0 ? (
            <p className="text-xs text-slate-500">No PDF reports generated for this asset yet.</p>
          ) : (
            <div className="space-y-2">
              {data.reports.map((rep: any) => (
                <div key={rep.id} className="flex items-center justify-between bg-navy-950 border border-navy-700 rounded p-2.5 text-xs">
                  <div className="flex items-center gap-2">
                    <FileText className="w-4 h-4 text-cyan-400" />
                    <div>
                      <div className="font-mono text-slate-200">{rep.report_code}</div>
                      <div className="text-[10px] text-slate-500">{rep.inspection_code} • {rep.created_at.slice(0, 10)}</div>
                    </div>
                  </div>
                  <a
                    href={getAuthMediaUrl(`/reports/${rep.id}/download`)}
                    className="text-cyan-400 hover:text-cyan-300 inline-flex items-center gap-1"
                  >
                    <Download className="w-3.5 h-3.5" /> PDF
                  </a>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
