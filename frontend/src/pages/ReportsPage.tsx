import React, { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { FileText, Download, ExternalLink, Plus } from 'lucide-react';
import { api, extractErrorMessage, getAuthMediaUrl } from '../services/api';
import { Inspection, InspectionReport } from '../types';
import { NoticeBanner, PageHeader } from '../components/UI';

export const ReportsPage: React.FC = () => {
  const [params] = useSearchParams();
  const qc = useQueryClient();

  const { data: inspections = [] } = useQuery<Inspection[]>({
    queryKey: ['inspections'],
    queryFn: async () => (await api.get('/inspections')).data,
  });
  const { data: reports = [] } = useQuery<InspectionReport[]>({
    queryKey: ['reports'],
    queryFn: async () => (await api.get('/reports')).data,
  });

  const [inspId, setInspId] = useState(params.get('inspection_id') || '');
  const activeInspId = inspId || inspections[0]?.id || '';
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');

  const genMutation = useMutation({
    mutationFn: async () =>
      (await api.post<InspectionReport>(`/reports/generate/${activeInspId}`, {})).data,
    onSuccess: (rep) => {
      qc.invalidateQueries({ queryKey: ['reports'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
      setInfo(`PDF Report ${rep.report_code} generated (${(rep.file_size_bytes / 1024).toFixed(1)} KB).`);
      setError('');
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title="Automated PDF Report Management"
        subtitle="Generate structured engineering PDF reports containing real imagery, candidate regions, features, model provenance, review notes, and disclaimers."
      />

      {error && <NoticeBanner variant="error">{error}</NoticeBanner>}
      {info && <NoticeBanner variant="info">{info}</NoticeBanner>}

      <div className="ts-card p-4 flex flex-col sm:flex-row gap-3 sm:items-end">
        <div className="flex-1">
          <label className="ts-label">Select Inspection Record</label>
          <select value={activeInspId} onChange={(e) => setInspId(e.target.value)} className="ts-input">
            {inspections.length === 0 && <option value="">No inspections available</option>}
            {inspections.map((i) => (
              <option key={i.id} value={i.id}>
                {i.inspection_code} — {i.equipment_name} ({i.inspection_date.slice(0, 10)})
              </option>
            ))}
          </select>
        </div>
        <button onClick={() => genMutation.mutate()} disabled={!activeInspId || genMutation.isPending} className="ts-btn-primary">
          <Plus className="w-4 h-4" /> {genMutation.isPending ? 'Generating PDF...' : 'Generate Inspection PDF'}
        </button>
      </div>

      <div className="ts-card overflow-x-auto">
        <div className="px-4 py-3 border-b border-navy-600/70 text-sm font-semibold text-slate-100">
          Report History ({reports.length})
        </div>
        <table className="w-full text-xs text-left">
          <thead className="bg-navy-950/60 text-slate-400 uppercase text-[10px]">
            <tr>
              <th className="px-4 py-2.5">Report ID</th>
              <th className="px-4 py-2.5">Inspection</th>
              <th className="px-4 py-2.5">Equipment</th>
              <th className="px-4 py-2.5">Model Provenance</th>
              <th className="px-4 py-2.5">Size</th>
              <th className="px-4 py-2.5">Generated</th>
              <th className="px-4 py-2.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-navy-700/70">
            {reports.length === 0 ? (
              <tr><td colSpan={7} className="px-4 py-8 text-center text-slate-500">No reports generated yet.</td></tr>
            ) : (
              reports.map((rep) => {
                const url = getAuthMediaUrl(`/reports/${rep.id}/download`);
                return (
                  <tr key={rep.id} className="hover:bg-navy-800/40">
                    <td className="px-4 py-2.5 font-mono text-cyan-300 flex items-center gap-1.5">
                      <FileText className="w-3.5 h-3.5" /> {rep.report_code}
                    </td>
                    <td className="px-4 py-2.5 font-mono">{rep.inspection_code}</td>
                    <td className="px-4 py-2.5 text-slate-200">{rep.equipment_name}</td>
                    <td className="px-4 py-2.5 font-mono text-slate-400">{rep.model_version_summary}</td>
                    <td className="px-4 py-2.5 font-mono">{(rep.file_size_bytes / 1024).toFixed(1)} KB</td>
                    <td className="px-4 py-2.5 font-mono text-slate-400">{rep.created_at.slice(0, 19).replace('T', ' ')}</td>
                    <td className="px-4 py-2.5 text-right">
                      <div className="inline-flex items-center gap-2">
                        <a href={url} target="_blank" rel="noreferrer" className="text-slate-300 hover:text-cyan-300 inline-flex items-center gap-1">
                          <ExternalLink className="w-3.5 h-3.5" /> Preview
                        </a>
                        <a href={url} download={`${rep.report_code}.pdf`} className="text-cyan-400 hover:text-cyan-300 inline-flex items-center gap-1 font-medium">
                          <Download className="w-3.5 h-3.5" /> Download
                        </a>
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
