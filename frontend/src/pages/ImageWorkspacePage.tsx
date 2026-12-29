import React, { useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { ZoomIn, ZoomOut, RotateCcw, Download, Play, SlidersHorizontal, Sparkles } from 'lucide-react';
import { api, getAuthMediaUrl, extractErrorMessage } from '../services/api';
import { Inspection, ProcessingJob } from '../types';
import { EmptyState, NoticeBanner, PageHeader, StatusBadge } from '../components/UI';

export const ImageWorkspacePage: React.FC = () => {
  const { inspectionId } = useParams<{ inspectionId: string }>();
  const qc = useQueryClient();
  const [selectedInspId, setSelectedInspId] = useState(inspectionId || '');
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const [viewMode, setViewMode] = useState<'original' | 'processed' | 'overlay' | 'side_by_side'>('side_by_side');
  const [overlayOpacity, setOverlayOpacity] = useState(0.5);
  const [selectedJobId, setSelectedJobId] = useState<string>('');
  const [errMsg, setErrMsg] = useState('');

  const { data: inspections = [] } = useQuery<Inspection[]>({
    queryKey: ['inspections'],
    queryFn: async () => (await api.get('/inspections')).data,
  });

  const activeId = inspectionId || selectedInspId || inspections[0]?.id || '';
  const activeInsp = inspections.find((i) => i.id === activeId);
  const activeImg = activeInsp?.images?.[activeInsp.images.length - 1];

  const { data: jobs = [] } = useQuery<ProcessingJob[]>({
    queryKey: ['processing-history', activeImg?.id],
    queryFn: async () => (await api.get(`/processing/image/${activeImg!.id}/history`)).data,
    enabled: !!activeImg?.id,
  });

  const activeJob = jobs.find((j) => j.id === selectedJobId) || jobs[0];

  const quickPipeline = useMutation({
    mutationFn: async () =>
      (await api.post(`/processing/${activeImg!.id}`, { operation: 'pipeline', parameters: { kernel_size: 5, clip_limit: 2.0, tile_grid_size: 8 } })).data,
    onSuccess: (job) => {
      setSelectedJobId(job.id);
      qc.invalidateQueries({ queryKey: ['processing-history', activeImg?.id] });
      qc.invalidateQueries({ queryKey: ['inspections'] });
      setErrMsg('');
    },
    onError: (err) => setErrMsg(extractErrorMessage(err)),
  });

  const origUrl = activeImg ? getAuthMediaUrl(`/images/${activeImg.id}/file`) : '';
  const procUrl = activeJob?.has_output
    ? getAuthMediaUrl(`/processing/${activeJob.id}/output?variant=${activeJob.has_overlay ? 'overlay' : 'processed'}`)
    : '';

  const resetView = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Thermal Image Workspace"
        subtitle="Inspect uploaded imagery with zoom, pan, overlay blending, metadata verification, and reproducible processing history."
        actions={
          <div className="flex items-center gap-2">
            <select
              value={activeId}
              onChange={(e) => {
                setSelectedInspId(e.target.value);
                setSelectedJobId('');
                resetView();
              }}
              className="ts-input w-64"
            >
              <option value="">Select inspection...</option>
              {inspections.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.inspection_code} — {i.equipment_name}
                </option>
              ))}
            </select>
            {activeImg && (
              <button onClick={() => quickPipeline.mutate()} disabled={quickPipeline.isPending} className="ts-btn-primary">
                <Play className="w-3.5 h-3.5" /> {quickPipeline.isPending ? 'Running...' : 'Run Default Pipeline'}
              </button>
            )}
          </div>
        }
      />

      {errMsg && <NoticeBanner variant="error">{errMsg}</NoticeBanner>}

      {!activeInsp || !activeImg ? (
        <EmptyState
          title="No thermal image selected"
          description="Select an inspection with an uploaded image, or upload a new thermal image to start inspecting."
          action={<Link to="/upload" className="ts-btn-primary">Upload Thermal Image</Link>}
        />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-4 gap-4">
          {/* Viewer Area */}
          <div className="xl:col-span-3 space-y-3">
            {/* Toolbar */}
            <div className="ts-card px-3 py-2 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1 bg-navy-950 border border-navy-600 rounded p-0.5 text-xs">
                {(
                  [
                    ['original', 'Original'],
                    ['processed', 'Processed'],
                    ['overlay', 'Overlay'],
                    ['side_by_side', 'Side by Side'],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    onClick={() => setViewMode(key)}
                    className={`px-2.5 py-1 rounded transition-colors ${
                      viewMode === key ? 'bg-cyan-600 text-white' : 'text-slate-400 hover:text-slate-100'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <div className="flex items-center gap-2">
                {viewMode === 'overlay' && (
                  <label className="flex items-center gap-1.5 text-[11px] text-slate-300">
                    Opacity
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.05}
                      value={overlayOpacity}
                      onChange={(e) => setOverlayOpacity(Number(e.target.value))}
                      className="w-20"
                    />
                  </label>
                )}
                <button onClick={() => setZoom((z) => Math.min(5, z + 0.25))} className="ts-btn-secondary !px-2 !py-1.5" title="Zoom in">
                  <ZoomIn className="w-3.5 h-3.5" />
                </button>
                <span className="text-[11px] font-mono text-slate-300 w-10 text-center">{Math.round(zoom * 100)}%</span>
                <button onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))} className="ts-btn-secondary !px-2 !py-1.5" title="Zoom out">
                  <ZoomOut className="w-3.5 h-3.5" />
                </button>
                <button onClick={resetView} className="ts-btn-secondary !px-2 !py-1.5" title="Reset view">
                  <RotateCcw className="w-3.5 h-3.5" />
                </button>
                {procUrl && (
                  <a href={procUrl} download className="ts-btn-secondary !px-2.5 !py-1.5 text-xs">
                    <Download className="w-3.5 h-3.5" /> Download
                  </a>
                )}
              </div>
            </div>

            {!activeImg.has_radiometric_data && (
              <NoticeBanner variant="warning">
                Absolute temperature measurements are unavailable for this image. Data kind: <strong>{activeImg.data_kind}</strong>.
              </NoticeBanner>
            )}

            {/* Canvas */}
            <div
              className="ts-card bg-black/80 min-h-[420px] max-h-[620px] overflow-hidden relative select-none cursor-grab active:cursor-grabbing flex items-center justify-center p-4"
              onMouseDown={(e) => {
                setDragging(true);
                setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
              }}
              onMouseMove={(e) => {
                if (dragging) setPan({ x: e.clientX - dragStart.x, y: e.clientY - dragStart.y });
              }}
              onMouseUp={() => setDragging(false)}
              onMouseLeave={() => setDragging(false)}
            >
              <div
                style={{
                  transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                  transition: dragging ? 'none' : 'transform 120ms ease-out',
                }}
                className="flex items-center justify-center gap-4 max-w-full"
              >
                {viewMode === 'original' && (
                  <img src={origUrl} alt="Original" draggable={false} className="max-h-[540px] rounded border border-navy-600" />
                )}
                {viewMode === 'processed' && (
                  procUrl ? (
                    <img src={procUrl} alt="Processed" draggable={false} className="max-h-[540px] rounded border border-cyan-500/40" />
                  ) : (
                    <div className="text-xs text-slate-400 p-8">No processing output yet. Click "Run Default Pipeline" or open Processing Lab.</div>
                  )
                )}
                {viewMode === 'overlay' && (
                  <div className="relative">
                    <img src={origUrl} alt="Original" draggable={false} className="max-h-[540px] rounded border border-navy-600" />
                    {procUrl && (
                      <img
                        src={procUrl}
                        alt="Overlay"
                        draggable={false}
                        style={{ opacity: overlayOpacity }}
                        className="absolute inset-0 w-full h-full object-contain rounded pointer-events-none"
                      />
                    )}
                  </div>
                )}
                {viewMode === 'side_by_side' && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="text-center">
                      <img src={origUrl} alt="Original" draggable={false} className="max-h-[480px] mx-auto rounded border border-navy-600" />
                      <div className="text-[11px] text-slate-400 mt-1.5 font-mono">Original ({activeImg.width}×{activeImg.height})</div>
                    </div>
                    <div className="text-center">
                      {procUrl ? (
                        <>
                          <img src={procUrl} alt="Processed" draggable={false} className="max-h-[480px] mx-auto rounded border border-cyan-500/40" />
                          <div className="text-[11px] text-cyan-300 mt-1.5 font-mono">
                            Processed: {activeJob?.operation} ({activeJob?.duration_ms} ms)
                          </div>
                        </>
                      ) : (
                        <div className="h-64 flex items-center justify-center rounded border border-dashed border-navy-600 text-xs text-slate-500 px-6">
                          Run preprocessing to compare side-by-side.
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <Link to={`/processing?image_id=${activeImg.id}`} className="ts-btn-secondary text-xs">
                <SlidersHorizontal className="w-3.5 h-3.5" /> Open Processing Lab
              </Link>
              <Link to={`/features?image_id=${activeImg.id}`} className="ts-btn-secondary text-xs">
                Extract Features
              </Link>
              <Link to={`/anomaly?inspection_id=${activeInsp.id}`} className="ts-btn-secondary text-xs">
                Run Anomaly Analysis
              </Link>
              <Link to={`/explainability?inspection_id=${activeInsp.id}`} className="ts-btn-secondary text-xs">
                <Sparkles className="w-3.5 h-3.5" /> Explainability
              </Link>
              <Link to={`/reports?inspection_id=${activeInsp.id}`} className="ts-btn-secondary text-xs">
                Generate PDF Report
              </Link>
            </div>
          </div>

          {/* Side Metadata & History Panel */}
          <div className="space-y-4">
            <div className="ts-card p-4 space-y-2 text-xs">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">Image Metadata</h3>
              <div className="flex justify-between"><span className="text-slate-500">File</span><span className="truncate max-w-[140px] text-slate-200">{activeImg.original_filename}</span></div>
              <div className="flex justify-between"><span className="text-slate-500">Format</span><span className="font-mono text-slate-200">{activeImg.image_format}</span></div>
              <div className="flex justify-between"><span className="text-slate-500">Resolution</span><span className="font-mono text-slate-200">{activeImg.width} × {activeImg.height}</span></div>
              <div className="flex justify-between"><span className="text-slate-500">Channels</span><span className="font-mono text-slate-200">{activeImg.channels}</span></div>
              <div className="flex justify-between"><span className="text-slate-500">Size</span><span className="font-mono text-slate-200">{(activeImg.file_size_bytes / 1024).toFixed(1)} KB</span></div>
              <div className="flex justify-between items-center"><span className="text-slate-500">Kind</span><StatusBadge status={activeImg.data_kind} /></div>
              <div className="flex justify-between"><span className="text-slate-500">Radiometric</span><span className="font-mono">{activeImg.has_radiometric_data ? 'Yes (verify)' : 'No'}</span></div>
              <div className="flex justify-between"><span className="text-slate-500">SHA-256</span><span className="font-mono text-[10px] text-slate-400">{activeImg.sha256_hash.slice(0, 12)}…</span></div>
            </div>

            <div className="ts-card p-4 space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Processing History ({jobs.length})</h3>
              {jobs.length === 0 ? (
                <p className="text-[11px] text-slate-500">No operations executed yet.</p>
              ) : (
                <div className="space-y-1.5 max-h-72 overflow-y-auto pr-1">
                  {jobs.map((j) => (
                    <button
                      key={j.id}
                      onClick={() => setSelectedJobId(j.id)}
                      className={`w-full text-left p-2 rounded border text-[11px] transition-colors ${
                        activeJob?.id === j.id
                          ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-200'
                          : 'bg-navy-950 border-navy-700 text-slate-300 hover:border-navy-500'
                      }`}
                    >
                      <div className="flex items-center justify-between font-mono">
                        <span className="font-medium">{j.operation}</span>
                        <span>{j.duration_ms}ms</span>
                      </div>
                      <div className="text-[10px] text-slate-500 truncate mt-0.5">{JSON.stringify(j.parameters)}</div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
