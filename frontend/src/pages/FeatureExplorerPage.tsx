import React, { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';
import { Download, Play } from 'lucide-react';
import { api, extractErrorMessage, getAuthMediaUrl } from '../services/api';
import { ExtractedFeature, Inspection } from '../types';
import { NoticeBanner, PageHeader } from '../components/UI';

export const FeatureExplorerPage: React.FC = () => {
  const [params] = useSearchParams();
  const qc = useQueryClient();

  const { data: inspections = [] } = useQuery<Inspection[]>({
    queryKey: ['inspections'],
    queryFn: async () => (await api.get('/inspections')).data,
  });
  const { data: featureRecords = [] } = useQuery<ExtractedFeature[]>({
    queryKey: ['features-all'],
    queryFn: async () => (await api.get('/features/all')).data,
  });

  const allImages = inspections.flatMap((i) =>
    i.images.map((im) => ({ ...im, label: `${i.inspection_code} — ${im.original_filename}` }))
  );
  const [imageId, setImageId] = useState(params.get('image_id') || '');
  const activeImageId = imageId || allImages[0]?.id || '';
  const [error, setError] = useState('');

  const extractMutation = useMutation({
    mutationFn: async () => (await api.post<ExtractedFeature>(`/features/extract/${activeImageId}`)).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['features-all'] });
      setError('');
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  const latest = featureRecords[0];
  const compareData = featureRecords.slice(0, 6).map((r, idx) => ({
    name: `F#${idx + 1} (${r.image_id.slice(0, 5)})`,
    mean: r.statistical_features.mean,
    std: r.statistical_features.std,
    p95: r.statistical_features.p95,
  }));

  return (
    <div className="space-y-5">
      <PageHeader
        title="Feature Extraction Explorer"
        subtitle="Extract statistical, GLCM texture, and spatial features from thermal images and export structured CSV datasets."
        actions={
          <div className="flex items-center gap-2 flex-wrap">
            <select value={activeImageId} onChange={(e) => setImageId(e.target.value)} className="ts-input w-64">
              {allImages.length === 0 && <option value="">No images available</option>}
              {allImages.map((im) => (
                <option key={im.id} value={im.id}>{im.label}</option>
              ))}
            </select>
            <button onClick={() => extractMutation.mutate()} disabled={!activeImageId || extractMutation.isPending} className="ts-btn-primary">
              <Play className="w-3.5 h-3.5" /> {extractMutation.isPending ? 'Extracting...' : 'Extract Features'}
            </button>
            {featureRecords.length > 0 && (
              <a href={getAuthMediaUrl('/features/all/export')} className="ts-btn-secondary">
                <Download className="w-3.5 h-3.5" /> Export CSV
              </a>
            )}
          </div>
        }
      />

      {error && <NoticeBanner variant="error">{error}</NoticeBanner>}
      <NoticeBanner variant="warning">
        All extracted features are computed from uncalibrated pixel intensities (0–255) unless radiometric arrays are explicitly verified.
      </NoticeBanner>

      {latest && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {[
            { title: 'Statistical Features', data: latest.statistical_features },
            { title: 'GLCM Texture Features', data: latest.texture_features },
            { title: 'Spatial Features', data: latest.spatial_features },
          ].map((sec) => (
            <div key={sec.title} className="ts-card p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-cyan-300 mb-3">{sec.title}</h3>
              <div className="space-y-1.5 text-xs font-mono">
                {Object.entries(sec.data).map(([k, v]) => (
                  <div key={k} className="flex justify-between border-b border-navy-700/60 pb-1">
                    <span className="text-slate-400">{k}</span>
                    <span className="text-slate-100">{String(v)}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {compareData.length > 0 && (
        <div className="ts-card p-4">
          <h3 className="text-sm font-semibold text-slate-100 mb-3">Recent Feature Extractions Comparison</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={compareData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f3154" />
                <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0b1220', borderColor: '#1f3154', fontSize: 12 }} />
                <Bar dataKey="mean" name="Mean" fill="#0ea5e9" />
                <Bar dataKey="std" name="Std Dev" fill="#8b5cf6" />
                <Bar dataKey="p95" name="P95" fill="#f59e0b" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
};
