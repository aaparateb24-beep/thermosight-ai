import React, { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip } from 'recharts';
import { Play, Download } from 'lucide-react';
import { api, extractErrorMessage, getAuthMediaUrl } from '../services/api';
import { Inspection, ProcessingJob } from '../types';
import { NoticeBanner, PageHeader } from '../components/UI';

const OPERATIONS = [
  { id: 'pipeline', label: 'Full Preprocessing Pipeline (Gray + Blur + CLAHE + Norm)' },
  { id: 'gaussian_blur', label: 'Gaussian Blur' },
  { id: 'median_blur', label: 'Median Filtering' },
  { id: 'bilateral_filter', label: 'Bilateral Filtering' },
  { id: 'clahe', label: 'CLAHE Contrast Enhancement' },
  { id: 'hist_eq', label: 'Histogram Equalisation' },
  { id: 'contrast_brightness', label: 'Contrast & Brightness' },
  { id: 'normalize', label: 'Intensity Normalisation' },
  { id: 'roi', label: 'Region of Interest (ROI) Extraction' },
  { id: 'hotspot_candidates', label: 'High-Intensity Candidate Region Detection' },
];

export const ProcessingLabPage: React.FC = () => {
  const [params] = useSearchParams();
  const { data: inspections = [] } = useQuery<Inspection[]>({
    queryKey: ['inspections'],
    queryFn: async () => (await api.get('/inspections')).data,
  });

  const allImages = inspections.flatMap((i) =>
    i.images.map((im) => ({ ...im, label: `${i.inspection_code} — ${im.original_filename}` }))
  );

  const [imageId, setImageId] = useState(params.get('image_id') || '');
  const activeImageId = imageId || allImages[0]?.id || '';
  const [operation, setOperation] = useState('clahe');
  const [opParams, setOpParams] = useState<Record<string, any>>({
    kernel_size: 5,
    sigma: 1.2,
    clip_limit: 2.0,
    tile_grid_size: 8,
    alpha: 1.2,
    beta: 0,
    d: 7,
    sigma_color: 50,
    sigma_space: 50,
    min_val: 0,
    max_val: 255,
    x: 20,
    y: 20,
    width: 100,
    height: 80,
    method: 'percentile',
    percentile: 92,
    min_area: 60,
  });
  const [result, setResult] = useState<ProcessingJob | null>(null);
  const [error, setError] = useState('');

  const runMutation = useMutation({
    mutationFn: async () =>
      (await api.post<ProcessingJob>(`/processing/${activeImageId}`, { operation, parameters: opParams })).data,
    onSuccess: (job) => {
      setResult(job);
      setError('');
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  const origHist = result?.result_summary?.original_histogram;
  const procHist = result?.result_summary?.processed_histogram;
  const histChartData = origHist?.bins
    ? origHist.bins
        .map((v: number, i: number) => ({ bin: i, original: v, processed: procHist?.bins?.[i] ?? 0 }))
        .filter((_: any, i: number) => i % 4 === 0)
    : [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Computer Vision Processing Lab"
        subtitle="Execute real OpenCV preprocessing, filtering, histogram analysis, ROI statistics, and high-intensity candidate-region detection."
      />

      {error && <NoticeBanner variant="error">{error}</NoticeBanner>}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Controls */}
        <div className="ts-card p-4 space-y-4">
          <div>
            <label className="ts-label">Source Thermal Image</label>
            <select value={activeImageId} onChange={(e) => setImageId(e.target.value)} className="ts-input">
              {allImages.length === 0 && <option value="">No images uploaded yet</option>}
              {allImages.map((im) => (
                <option key={im.id} value={im.id}>{im.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="ts-label">OpenCV Operation</label>
            <select value={operation} onChange={(e) => setOperation(e.target.value)} className="ts-input">
              {OPERATIONS.map((op) => (
                <option key={op.id} value={op.id}>{op.label}</option>
              ))}
            </select>
          </div>

          {/* Dynamic Parameter Controls */}
          {(operation === 'gaussian_blur' || operation === 'median_blur' || operation === 'pipeline') && (
            <div className="space-y-2">
              <label className="ts-label">Kernel Size: {opParams.kernel_size}</label>
              <input
                type="range" min={3} max={25} step={2}
                value={opParams.kernel_size}
                onChange={(e) => setOpParams({ ...opParams, kernel_size: Number(e.target.value) })}
                className="w-full"
              />
            </div>
          )}
          {operation === 'gaussian_blur' && (
            <div>
              <label className="ts-label">Sigma: {opParams.sigma}</label>
              <input
                type="range" min={0} max={8} step={0.2}
                value={opParams.sigma}
                onChange={(e) => setOpParams({ ...opParams, sigma: Number(e.target.value) })}
                className="w-full"
              />
            </div>
          )}
          {(operation === 'clahe' || operation === 'pipeline') && (
            <>
              <div>
                <label className="ts-label">CLAHE Clip Limit: {opParams.clip_limit}</label>
                <input
                  type="range" min={0.5} max={10} step={0.5}
                  value={opParams.clip_limit}
                  onChange={(e) => setOpParams({ ...opParams, clip_limit: Number(e.target.value) })}
                  className="w-full"
                />
              </div>
              <div>
                <label className="ts-label">Tile Grid Size: {opParams.tile_grid_size}</label>
                <input
                  type="range" min={2} max={16} step={1}
                  value={opParams.tile_grid_size}
                  onChange={(e) => setOpParams({ ...opParams, tile_grid_size: Number(e.target.value) })}
                  className="w-full"
                />
              </div>
            </>
          )}
          {operation === 'bilateral_filter' && (
            <div className="grid grid-cols-2 gap-2">
              <div><label className="ts-label">Diameter d</label><input type="number" className="ts-input" value={opParams.d} onChange={(e) => setOpParams({ ...opParams, d: Number(e.target.value) })} /></div>
              <div><label className="ts-label">Sigma Color</label><input type="number" className="ts-input" value={opParams.sigma_color} onChange={(e) => setOpParams({ ...opParams, sigma_color: Number(e.target.value) })} /></div>
            </div>
          )}
          {operation === 'contrast_brightness' && (
            <div className="space-y-2">
              <div><label className="ts-label">Contrast (alpha): {opParams.alpha}</label><input type="range" min={0.4} max={3} step={0.1} value={opParams.alpha} onChange={(e) => setOpParams({ ...opParams, alpha: Number(e.target.value) })} className="w-full" /></div>
              <div><label className="ts-label">Brightness (beta): {opParams.beta}</label><input type="range" min={-80} max={80} step={5} value={opParams.beta} onChange={(e) => setOpParams({ ...opParams, beta: Number(e.target.value) })} className="w-full" /></div>
            </div>
          )}
          {operation === 'roi' && (
            <div className="grid grid-cols-2 gap-2">
              <div><label className="ts-label">X (px)</label><input type="number" className="ts-input" value={opParams.x} onChange={(e) => setOpParams({ ...opParams, x: Number(e.target.value) })} /></div>
              <div><label className="ts-label">Y (px)</label><input type="number" className="ts-input" value={opParams.y} onChange={(e) => setOpParams({ ...opParams, y: Number(e.target.value) })} /></div>
              <div><label className="ts-label">Width (px)</label><input type="number" className="ts-input" value={opParams.width} onChange={(e) => setOpParams({ ...opParams, width: Number(e.target.value) })} /></div>
              <div><label className="ts-label">Height (px)</label><input type="number" className="ts-input" value={opParams.height} onChange={(e) => setOpParams({ ...opParams, height: Number(e.target.value) })} /></div>
            </div>
          )}
          {operation === 'hotspot_candidates' && (
            <div className="space-y-2">
              <div>
                <label className="ts-label">Detection Method</label>
                <select value={opParams.method} onChange={(e) => setOpParams({ ...opParams, method: e.target.value })} className="ts-input">
                  <option value="percentile">Percentile Thresholding</option>
                  <option value="adaptive">Adaptive Gaussian Thresholding</option>
                </select>
              </div>
              {opParams.method === 'percentile' && (
                <div>
                  <label className="ts-label">Intensity Percentile: {opParams.percentile}th</label>
                  <input type="range" min={60} max={99.5} step={0.5} value={opParams.percentile} onChange={(e) => setOpParams({ ...opParams, percentile: Number(e.target.value) })} className="w-full" />
                </div>
              )}
              <div>
                <label className="ts-label">Min Region Area (px): {opParams.min_area}</label>
                <input type="number" className="ts-input" value={opParams.min_area} onChange={(e) => setOpParams({ ...opParams, min_area: Number(e.target.value) })} />
              </div>
            </div>
          )}

          <button onClick={() => runMutation.mutate()} disabled={!activeImageId || runMutation.isPending} className="ts-btn-primary w-full">
            <Play className="w-3.5 h-3.5" /> {runMutation.isPending ? 'Processing...' : 'Execute Operation'}
          </button>

          <NoticeBanner variant="warning">
            Intensity statistics (0-255 pixel scale) are NOT equivalent to physical temperature unless calibrated radiometric data is verified.
          </NoticeBanner>
        </div>

        {/* Outputs */}
        <div className="lg:col-span-2 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="ts-card p-3">
              <div className="text-[11px] font-mono text-slate-400 mb-2">Original Image</div>
              {activeImageId ? (
                <img src={getAuthMediaUrl(`/images/${activeImageId}/file`)} alt="original" className="w-full max-h-72 object-contain rounded bg-black/50" />
              ) : (
                <div className="h-48 flex items-center justify-center text-xs text-slate-500">Select an image</div>
              )}
            </div>

            <div className="ts-card p-3">
              <div className="flex items-center justify-between mb-2">
                <div className="text-[11px] font-mono text-cyan-300">
                  {result ? `Processed (${result.operation}, ${result.duration_ms}ms)` : 'Processed Output'}
                </div>
                {result && (
                  <a
                    href={getAuthMediaUrl(`/processing/${result.id}/output?variant=${result.has_overlay ? 'overlay' : 'processed'}`)}
                    download
                    className="text-[11px] text-cyan-400 hover:underline inline-flex items-center gap-1"
                  >
                    <Download className="w-3 h-3" /> Save PNG
                  </a>
                )}
              </div>
              {result ? (
                <img
                  src={getAuthMediaUrl(`/processing/${result.id}/output?variant=${result.has_overlay ? 'overlay' : 'processed'}`)}
                  alt="processed"
                  className="w-full max-h-72 object-contain rounded bg-black/50"
                />
              ) : (
                <div className="h-48 flex items-center justify-center text-xs text-slate-500">Run an operation to preview output</div>
              )}
            </div>
          </div>

          {result?.result_summary?.roi && (
            <div className="ts-card p-4">
              <h3 className="text-xs font-semibold text-slate-200 mb-2">ROI Pixel-Intensity Statistics</h3>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs font-mono">
                <div><span className="text-slate-500 block">Pixels</span>{result.result_summary.roi.pixel_count}</div>
                <div><span className="text-slate-500 block">Mean</span>{result.result_summary.roi.mean_intensity}</div>
                <div><span className="text-slate-500 block">Min</span>{result.result_summary.roi.min_intensity}</div>
                <div><span className="text-slate-500 block">Max</span>{result.result_summary.roi.max_intensity}</div>
                <div><span className="text-slate-500 block">Std Dev</span>{result.result_summary.roi.std_intensity}</div>
              </div>
            </div>
          )}

          {result?.result_summary?.candidate_regions && (
            <div className="ts-card overflow-x-auto">
              <div className="px-4 py-2.5 border-b border-navy-600/70 flex justify-between items-center">
                <h3 className="text-xs font-semibold text-slate-200">
                  High-Intensity Candidate Regions ({result.result_summary.candidate_count})
                </h3>
                <span className="text-[10px] font-mono text-slate-400">{result.result_summary.threshold_description}</span>
              </div>
              <table className="w-full text-xs text-left font-mono">
                <thead className="bg-navy-950/60 text-slate-400 text-[10px]">
                  <tr>
                    <th className="px-3 py-2">ID</th>
                    <th className="px-3 py-2">Area (px)</th>
                    <th className="px-3 py-2">Centroid</th>
                    <th className="px-3 py-2">BBox</th>
                    <th className="px-3 py-2">Mean</th>
                    <th className="px-3 py-2">Max</th>
                    <th className="px-3 py-2">Rel Z</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-navy-700/70">
                  {result.result_summary.candidate_regions.map((r: any) => (
                    <tr key={r.region_id}>
                      <td className="px-3 py-1.5 text-cyan-300">R{r.region_id}</td>
                      <td className="px-3 py-1.5">{r.area_px} ({r.area_pct}%)</td>
                      <td className="px-3 py-1.5">({r.centroid.x}, {r.centroid.y})</td>
                      <td className="px-3 py-1.5">{r.bbox.width}×{r.bbox.height}</td>
                      <td className="px-3 py-1.5">{r.mean_intensity}</td>
                      <td className="px-3 py-1.5">{r.max_intensity}</td>
                      <td className="px-3 py-1.5">{r.relative_z_score}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {histChartData.length > 0 && (
            <div className="ts-card p-4">
              <h3 className="text-xs font-semibold text-slate-200 mb-1">Intensity Histogram (0–255 Pixel Scale)</h3>
              <p className="text-[11px] text-slate-400 mb-3 font-mono">
                Original mean={origHist.mean} (σ={origHist.std}, p95={origHist.percentiles.p95}) | Processed mean={procHist.mean} (σ={procHist.std})
              </p>
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={histChartData}>
                    <XAxis dataKey="bin" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0b1220', borderColor: '#1f3154', fontSize: 11 }} />
                    <Bar dataKey="original" name="Original" fill="#3b82f6" />
                    <Bar dataKey="processed" name="Processed" fill="#06b6d4" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
