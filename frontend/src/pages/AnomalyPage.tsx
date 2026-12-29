import React, { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, Play, CheckSquare } from 'lucide-react';
import { api, extractErrorMessage, getAuthMediaUrl } from '../services/api';
import { AnomalyResult, Inspection, ModelVersion } from '../types';
import { NoticeBanner, PageHeader, StatusBadge } from '../components/UI';

export const AnomalyPage: React.FC = () => {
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

  const [modelVersionId, setModelVersionId] = useState('');
  const [threshold, setThreshold] = useState('');
  const [percentile, setPercentile] = useState(92);
  const [reviewStatus, setReviewStatus] = useState('reviewed');
  const [reviewNotes, setReviewNotes] = useState('');
  const [error, setError] = useState('');

  const { data: results = [] } = useQuery<AnomalyResult[]>({
    queryKey: ['anomaly-results', activeInspId],
    queryFn: async () => (await api.get(`/anomaly/${activeInspId}`)).data,
    enabled: !!activeInspId,
  });

  const { data: reviews = [] } = useQuery<any[]>({
    queryKey: ['reviews', activeInspId],
    queryFn: async () => (await api.get(`/inspections/${activeInspId}/reviews`)).data,
    enabled: !!activeInspId,
  });

  const analyzeMutation = useMutation({
    mutationFn: async () =>
      (await api.post<AnomalyResult>(`/anomaly/analyze/${activeImg!.id}`, {
        model_version_id: modelVersionId || null,
        threshold: threshold ? Number(threshold) : null,
        include_candidate_regions: true,
        region_percentile: percentile,
      })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['anomaly-results', activeInspId] });
      qc.invalidateQueries({ queryKey: ['inspections'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
      setError('');
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  const reviewMutation = useMutation({
    mutationFn: async () =>
      api.post(`/inspections/${activeInspId}/reviews`, { status: reviewStatus, notes: reviewNotes }),
    onSuccess: () => {
      setReviewNotes('');
      qc.invalidateQueries({ queryKey: ['reviews', activeInspId] });
      qc.invalidateQueries({ queryKey: ['inspections'] });
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  const latest = results[0];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Anomaly Detection Engine"
        subtitle="Run trained ML models or explicit baseline intensity screening with configurable thresholds and human-in-the-loop review."
      />

      <NoticeBanner variant="warning">
        Anomaly scores measure divergence relative to a baseline or training set — they are <strong>NOT</strong> fault probabilities
        and do NOT confirm equipment failure. All flagged findings require qualified engineering review.
      </NoticeBanner>
      {error && <NoticeBanner variant="error">{error}</NoticeBanner>}

      <div className="ts-card p-4 grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
        <div className="md:col-span-2">
          <label className="ts-label">Inspection</label>
          <select value={activeInspId} onChange={(e) => setInspId(e.target.value)} className="ts-input">
            {inspections.filter((i) => i.images.length > 0).map((i) => (
              <option key={i.id} value={i.id}>{i.inspection_code} — {i.equipment_name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="ts-label">Model (Optional)</label>
          <select value={modelVersionId} onChange={(e) => setModelVersionId(e.target.value)} className="ts-input">
            <option value="">Baseline Intensity Screener (rule)</option>
            {trained.map((m) => (
              <option key={m.id} value={m.id}>{m.model_name} v{m.version}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="ts-label">Threshold Override</label>
          <input type="number" step="0.01" placeholder="Model default" value={threshold} onChange={(e) => setThreshold(e.target.value)} className="ts-input" />
        </div>
        <button onClick={() => analyzeMutation.mutate()} disabled={!activeImg || analyzeMutation.isPending} className="ts-btn-primary">
          <Play className="w-3.5 h-3.5" /> {analyzeMutation.isPending ? 'Analyzing...' : 'Run Analysis'}
        </button>
      </div>

      {latest && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="ts-card p-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-200 flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-amber-400" /> Latest Output
              </span>
              <StatusBadge status={latest.is_flagged ? 'anomaly_flagged' : 'no_anomaly_flagged'} />
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs font-mono">
              <div className="bg-navy-950 p-2.5 rounded border border-navy-700">
                <span className="text-slate-500 block font-sans text-[10px]">Anomaly Score</span>
                <span className="text-lg text-slate-100">{latest.anomaly_score}</span>
              </div>
              <div className="bg-navy-950 p-2.5 rounded border border-navy-700">
                <span className="text-slate-500 block font-sans text-[10px]">Threshold</span>
                <span className="text-lg text-amber-300">{latest.threshold}</span>
              </div>
            </div>
            <div className="text-xs space-y-1 text-slate-300">
              <div><strong>Model:</strong> <span className="font-mono">{latest.model_name} v{latest.model_version_str}</span></div>
              <div><strong>Method:</strong> <span className="font-mono">{latest.method}</span></div>
              <div><strong>Label:</strong> <span className="font-mono">{latest.predicted_label}</span></div>
              {latest.inference_time_ms != null && <div><strong>Inference:</strong> {latest.inference_time_ms} ms</div>}
            </div>
            <p className="text-[11px] text-slate-400 leading-relaxed">{latest.score_interpretation}</p>
          </div>

          <div className="ts-card p-4 lg:col-span-2">
            <div className="text-xs font-semibold text-slate-200 mb-2">
              Candidate Region Overlay ({latest.candidate_regions?.length ?? 0} regions at {percentile}th percentile)
            </div>
            {latest.has_overlay ? (
              <img src={getAuthMediaUrl(`/anomaly/result/${latest.id}/overlay`)} alt="anomaly overlay" className="max-h-72 rounded bg-black/60 mx-auto" />
            ) : (
              <div className="h-48 flex items-center justify-center text-xs text-slate-500">No overlay generated</div>
            )}
          </div>
        </div>
      )}

      {/* Human Review Workflow */}
      {activeInsp && (
        <div className="ts-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
              <CheckSquare className="w-4 h-4 text-cyan-400" /> Engineer Human Review ({activeInsp.inspection_code})
            </h2>
            <StatusBadge status={activeInsp.review_status} />
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              reviewMutation.mutate();
            }}
            className="grid grid-cols-1 md:grid-cols-4 gap-3 items-start"
          >
            <select value={reviewStatus} onChange={(e) => setReviewStatus(e.target.value)} className="ts-input">
              <option value="pending_review">Pending Review</option>
              <option value="reviewed">Reviewed</option>
              <option value="escalated">Escalated for Investigation</option>
              <option value="closed">Closed</option>
            </select>
            <input
              required
              minLength={2}
              placeholder="Enter engineering review notes..."
              value={reviewNotes}
              onChange={(e) => setReviewNotes(e.target.value)}
              className="ts-input md:col-span-2"
            />
            <button type="submit" disabled={reviewMutation.isPending} className="ts-btn-primary">
              Save Review
            </button>
          </form>
          {reviews.length > 0 && (
            <div className="space-y-2">
              {reviews.map((r) => (
                <div key={r.id} className="bg-navy-950 border border-navy-700 rounded p-2.5 text-xs flex justify-between gap-4">
                  <div>
                    <div className="text-slate-200">{r.notes}</div>
                    <div className="text-[10px] text-slate-500 mt-1">{r.reviewer_name} • {r.created_at.slice(0, 19).replace('T', ' ')}Z</div>
                  </div>
                  <StatusBadge status={r.status} />
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
