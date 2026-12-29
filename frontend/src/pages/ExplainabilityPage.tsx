import React, { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';
import { Sparkles, Download } from 'lucide-react';
import { api, extractErrorMessage, getAuthMediaUrl } from '../services/api';
import { ExplainabilityResult, Inspection, ModelVersion } from '../types';
import { NoticeBanner, PageHeader } from '../components/UI';

export const ExplainabilityPage: React.FC = () => {
  const [params] = useSearchParams();
  const qc = useQueryClient();

  const { data: inspections = [] } = useQuery<Inspection[]>({
    queryKey: ['inspections'],
    queryFn: async () => (await api.get('/inspections')).data,
  });
  const { data: models = [] } = useQuery<ModelVersion[]>({
    queryKey: ['ml-models'],
    queryFn: async () => (await api.get('/ml/models')).data,
  });

  const trained = models.filter((m) => m.is_trained);
  const [inspId, setInspId] = useState(params.get('inspection_id') || '');
  const activeInspId = inspId || inspections.find((i) => i.images.length > 0)?.id || '';
  const activeInsp = inspections.find((i) => i.id === activeInspId);
  const activeImg = activeInsp?.images?.[activeInsp.images.length - 1];

  const [mvId, setMvId] = useState('');
  const [opacity, setOpacity] = useState(0.55);
  const [error, setError] = useState('');

  const { data: results = [] } = useQuery<ExplainabilityResult[]>({
    queryKey: ['explainability', activeInspId],
    queryFn: async () => (await api.get(`/explainability/${activeInspId}`)).data,
    enabled: !!activeInspId,
  });

  const runMutation = useMutation({
    mutationFn: async () =>
      (await api.post<ExplainabilityResult>(`/explainability/generate/${activeInspId}`, {
        model_version_id: mvId || trained[0]?.id || null,
      })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['explainability', activeInspId] });
      setError('');
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  const latest = results[0];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Explainable AI Panel"
        subtitle="Generate model-grounded Grad-CAM heatmaps (CNNs), reconstruction error maps (Autoencoders), or feature attribution charts (classical ML)."
      />

      {error && <NoticeBanner variant="error">{error}</NoticeBanner>}
      {trained.length === 0 && (
        <NoticeBanner variant="warning">
          No trained models available yet. Train a model in the Model Laboratory to compute real prediction explanations.
        </NoticeBanner>
      )}

      <div className="ts-card p-4 grid grid-cols-1 md:grid-cols-3 gap-3 items-end">
        <div>
          <label className="ts-label">Inspection</label>
          <select value={activeInspId} onChange={(e) => setInspId(e.target.value)} className="ts-input">
            {inspections.filter((i) => i.images.length > 0).map((i) => (
              <option key={i.id} value={i.id}>{i.inspection_code} — {i.equipment_name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="ts-label">Trained Model</label>
          <select value={mvId || trained[0]?.id || ''} onChange={(e) => setMvId(e.target.value)} className="ts-input">
            {trained.map((m) => (
              <option key={m.id} value={m.id}>{m.model_name} v{m.version} ({m.model_type})</option>
            ))}
          </select>
        </div>
        <button onClick={() => runMutation.mutate()} disabled={!activeInspId || trained.length === 0 || runMutation.isPending} className="ts-btn-primary">
          <Sparkles className="w-3.5 h-3.5" /> {runMutation.isPending ? 'Computing...' : 'Generate Explanation'}
        </button>
      </div>

      {latest && (
        <div className="space-y-4">
          <div className="ts-card p-4 space-y-2 text-xs">
            <div className="flex flex-wrap justify-between gap-2">
              <span className="font-mono text-cyan-300">
                Method: {latest.method} | Model: {latest.model_used} v{latest.model_version_str}
              </span>
              {latest.target_label && <span className="font-mono text-slate-300">Target: {latest.target_label}</span>}
            </div>
            <p className="text-slate-200">{latest.output_summary}</p>
            <p className="text-[11px] text-amber-300/90 italic">Limitations: {latest.limitations}</p>
          </div>

          {latest.has_heatmap && activeImg && (
            <div className="ts-card p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label className="text-xs text-slate-300 flex items-center gap-2">
                  Heatmap Opacity: {Math.round(opacity * 100)}%
                  <input type="range" min={0} max={1} step={0.05} value={opacity} onChange={(e) => setOpacity(Number(e.target.value))} className="w-28" />
                </label>
                <a href={getAuthMediaUrl(`/explainability/artifact/${latest.id}/overlay`)} download className="ts-btn-secondary text-xs">
                  <Download className="w-3.5 h-3.5" /> Download Overlay
                </a>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="text-center">
                  <img src={getAuthMediaUrl(`/images/${activeImg.id}/file`)} alt="original" className="max-h-72 mx-auto rounded border border-navy-600" />
                  <div className="text-[11px] text-slate-400 mt-1">Original Image</div>
                </div>
                <div className="text-center">
                  <div className="relative inline-block">
                    <img src={getAuthMediaUrl(`/images/${activeImg.id}/file`)} alt="base" className="max-h-72 rounded border border-navy-600" />
                    <img
                      src={getAuthMediaUrl(`/explainability/artifact/${latest.id}/heatmap`)}
                      alt="heatmap"
                      style={{ opacity }}
                      className="absolute inset-0 w-full h-full object-contain rounded pointer-events-none"
                    />
                  </div>
                  <div className="text-[11px] text-cyan-300 mt-1">{latest.method} Overlay</div>
                </div>
              </div>
            </div>
          )}

          {latest.feature_attributions && latest.feature_attributions.length > 0 && (
            <div className="ts-card p-4">
              <h3 className="text-xs font-semibold text-slate-200 mb-3">Top Influential Features (Contribution)</h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={latest.feature_attributions.slice(0, 10)} layout="vertical" margin={{ left: 100 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f3154" />
                    <XAxis type="number" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <YAxis type="category" dataKey="feature" width={140} tick={{ fill: '#cbd5e1', fontSize: 10 }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0b1220', borderColor: '#1f3154', fontSize: 11 }} />
                    <Bar dataKey="contribution" name="Contribution" fill="#06b6d4" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
