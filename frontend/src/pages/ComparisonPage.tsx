import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { GitCompare, AlertTriangle } from 'lucide-react';
import { api, extractErrorMessage, getAuthMediaUrl } from '../services/api';
import { Comparison, Equipment, Inspection } from '../types';
import { NoticeBanner, PageHeader } from '../components/UI';

export const ComparisonPage: React.FC = () => {
  const qc = useQueryClient();
  const { data: equipmentList = [] } = useQuery<Equipment[]>({
    queryKey: ['equipment'],
    queryFn: async () => (await api.get('/equipment')).data,
  });
  const [equipmentId, setEquipmentId] = useState('');
  const activeEqId = equipmentId || equipmentList[0]?.id || '';

  const { data: inspections = [] } = useQuery<Inspection[]>({
    queryKey: ['inspections', activeEqId],
    queryFn: async () => (await api.get('/inspections', { params: { equipment_id: activeEqId } })).data,
    enabled: !!activeEqId,
  });
  const { data: history = [] } = useQuery<Comparison[]>({
    queryKey: ['comparisons', activeEqId],
    queryFn: async () => (await api.get('/comparisons', { params: { equipment_id: activeEqId } })).data,
    enabled: !!activeEqId,
  });

  const [prevId, setPrevId] = useState('');
  const [currId, setCurrId] = useState('');
  const [activeComp, setActiveComp] = useState<Comparison | null>(null);
  const [error, setError] = useState('');

  const runMutation = useMutation({
    mutationFn: async () =>
      (await api.post<Comparison>('/comparisons', { equipment_id: activeEqId, previous_inspection_id: prevId, current_inspection_id: currId })).data,
    onSuccess: (comp) => {
      setActiveComp(comp);
      qc.invalidateQueries({ queryKey: ['comparisons', activeEqId] });
      setError('');
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  const shown = activeComp || history[0] || null;
  const withImages = inspections.filter((i) => i.images.length > 0);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Historical Inspection Comparison"
        subtitle="Compare two inspections with ORB feature-based image registration, SSIM/difference heatmaps, feature deltas, and comparability warnings."
      />

      {error && <NoticeBanner variant="error">{error}</NoticeBanner>}

      <div className="ts-card p-4 grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
        <div>
          <label className="ts-label">Equipment</label>
          <select value={activeEqId} onChange={(e) => { setEquipmentId(e.target.value); setPrevId(''); setCurrId(''); setActiveComp(null); }} className="ts-input">
            {equipmentList.map((eq) => (
              <option key={eq.id} value={eq.id}>{eq.asset_tag} — {eq.name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="ts-label">Previous Inspection</label>
          <select value={prevId} onChange={(e) => setPrevId(e.target.value)} className="ts-input">
            <option value="">Select baseline...</option>
            {withImages.map((i) => (
              <option key={i.id} value={i.id}>{i.inspection_code} ({i.inspection_date.slice(0, 10)})</option>
            ))}
          </select>
        </div>
        <div>
          <label className="ts-label">Current Inspection</label>
          <select value={currId} onChange={(e) => setCurrId(e.target.value)} className="ts-input">
            <option value="">Select current...</option>
            {withImages.map((i) => (
              <option key={i.id} value={i.id}>{i.inspection_code} ({i.inspection_date.slice(0, 10)})</option>
            ))}
          </select>
        </div>
        <button
          onClick={() => runMutation.mutate()}
          disabled={!activeEqId || !prevId || !currId || prevId === currId || runMutation.isPending}
          className="ts-btn-primary"
        >
          <GitCompare className="w-4 h-4" /> {runMutation.isPending ? 'Aligning...' : 'Compare Inspections'}
        </button>
      </div>

      {shown && (
        <div className="space-y-4">
          {shown.comparability_warnings.length > 0 && (
            <div className="ts-card p-4 border-amber-500/40 bg-amber-950/20 space-y-1.5">
              <div className="flex items-center gap-2 text-xs font-semibold text-amber-300">
                <AlertTriangle className="w-4 h-4" /> Comparability Warnings ({shown.comparability_warnings.length})
              </div>
              <ul className="list-disc list-inside text-xs text-amber-200/90 space-y-1">
                {shown.comparability_warnings.map((w, idx) => (
                  <li key={idx}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs font-mono">
            <div className="ts-card p-3"><span className="text-slate-500 block">Alignment</span><span className="text-cyan-300">{shown.alignment_status}</span></div>
            <div className="ts-card p-3"><span className="text-slate-500 block">Reg. Quality</span>{shown.registration_quality ?? 'N/A'}</div>
            <div className="ts-card p-3"><span className="text-slate-500 block">SSIM</span>{shown.diff_statistics.ssim ?? 'N/A'}</div>
            <div className="ts-card p-3"><span className="text-slate-500 block">Mean Abs Diff (0-255)</span>{shown.diff_statistics.mean_abs_intensity_diff}</div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
            {[
              { label: 'Previous Image', url: getAuthMediaUrl(`/images/${shown.previous_image_id}/file`) },
              { label: 'Current Image', url: getAuthMediaUrl(`/images/${shown.current_image_id}/file`) },
              { label: 'Blended Overlay', url: getAuthMediaUrl(`/comparisons/${shown.id}/image/overlay`) },
              { label: 'Difference Heatmap', url: getAuthMediaUrl(`/comparisons/${shown.id}/image/diff`) },
            ].map((panel) => (
              <div key={panel.label} className="ts-card p-2.5">
                <div className="text-[11px] font-mono text-slate-400 mb-1.5">{panel.label}</div>
                <img src={panel.url} alt={panel.label} className="w-full h-44 object-contain rounded bg-black/60" />
              </div>
            ))}
          </div>

          {shown.anomaly_delta && (
            <NoticeBanner variant="info">
              Anomaly Score Comparison: prev={shown.anomaly_delta.previous_score}, curr={shown.anomaly_delta.current_score} — {shown.anomaly_delta.note}
            </NoticeBanner>
          )}

          <div className="ts-card overflow-x-auto">
            <div className="px-4 py-2.5 border-b border-navy-600/70 text-xs font-semibold text-slate-200">
              Feature Deltas (Pixel Intensity Space)
            </div>
            <table className="w-full text-xs font-mono text-left">
              <thead className="bg-navy-950/60 text-slate-400 text-[10px]">
                <tr>
                  <th className="px-4 py-2">Feature</th>
                  <th className="px-4 py-2">Previous</th>
                  <th className="px-4 py-2">Current</th>
                  <th className="px-4 py-2">Delta</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-navy-700/70">
                {Object.entries(shown.feature_deltas).slice(0, 15).map(([k, v]) => (
                  <tr key={k}>
                    <td className="px-4 py-1.5 text-slate-300">{k}</td>
                    <td className="px-4 py-1.5">{v.previous}</td>
                    <td className="px-4 py-1.5">{v.current}</td>
                    <td className={`px-4 py-1.5 ${v.delta > 0 ? 'text-amber-300' : v.delta < 0 ? 'text-cyan-300' : 'text-slate-400'}`}>
                      {v.delta > 0 ? `+${v.delta}` : v.delta}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
