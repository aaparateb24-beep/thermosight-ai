import React, { useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate, useSearchParams, Link } from 'react-router-dom';
import { UploadCloud, CheckCircle2, FileImage, X } from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { Inspection, ThermalImage } from '../types';
import { NoticeBanner, PageHeader, StatusBadge } from '../components/UI';

export const ImageUploadPage: React.FC = () => {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  const { data: inspections = [] } = useQuery<Inspection[]>({
    queryKey: ['inspections'],
    queryFn: async () => (await api.get('/inspections')).data,
  });

  const [inspectionId, setInspectionId] = useState(params.get('inspection_id') || '');
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [declaredSynthetic, setDeclaredSynthetic] = useState(false);
  const [progress, setProgress] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [uploaded, setUploaded] = useState<ThermalImage | null>(null);

  const pickFile = (f: File | null) => {
    setError('');
    setUploaded(null);
    setFile(f);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(f ? URL.createObjectURL(f) : null);
  };

  const handleUpload = async () => {
    if (!inspectionId) {
      setError('Select an inspection record first.');
      return;
    }
    if (!file) {
      setError('Choose a PNG, JPG, JPEG, or TIFF thermal image.');
      return;
    }
    setError('');
    setUploading(true);
    setProgress(0);
    const fd = new FormData();
    fd.append('inspection_id', inspectionId);
    fd.append('file', file);
    fd.append('declared_synthetic', String(declaredSynthetic));

    const ctrl = new AbortController();
    abortRef.current = ctrl;
    try {
      const { data } = await api.post<ThermalImage>('/images/upload', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
        signal: ctrl.signal,
        onUploadProgress: (evt) => {
          if (evt.total) setProgress(Math.round((evt.loaded / evt.total) * 100));
        },
      });
      setUploaded(data);
      qc.invalidateQueries({ queryKey: ['inspections'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setUploading(false);
      abortRef.current = null;
    }
  };

  return (
    <div className="max-w-3xl space-y-5">
      <PageHeader
        title="Thermal Image Upload"
        subtitle="Upload PNG, JPG, JPEG, or TIFF imagery (max 25 MB). Files are validated for format, dimensions, integrity, and radiometric metadata."
      />

      {error && <NoticeBanner variant="error">{error}</NoticeBanner>}

      <div className="ts-card p-6 space-y-5">
        <div>
          <label className="ts-label">Associate with Inspection Record *</label>
          <select
            value={inspectionId}
            onChange={(e) => setInspectionId(e.target.value)}
            className="ts-input"
          >
            <option value="">Select inspection...</option>
            {inspections.map((insp) => (
              <option key={insp.id} value={insp.id}>
                {insp.inspection_code} — {insp.equipment_name} ({insp.inspection_date.slice(0, 10)})
              </option>
            ))}
          </select>
          {inspections.length === 0 && (
            <p className="text-[11px] text-amber-300 mt-1.5">
              No inspections available. <Link to="/inspections/new" className="underline">Create one first</Link>.
            </p>
          )}
        </div>

        {/* Dropzone */}
        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            if (e.dataTransfer.files?.[0]) pickFile(e.dataTransfer.files[0]);
          }}
          onClick={() => fileRef.current?.click()}
          className="border-2 border-dashed border-navy-600 hover:border-cyan-500/70 rounded-lg p-8 text-center cursor-pointer transition-colors bg-navy-950/60"
        >
          <input
            ref={fileRef}
            type="file"
            accept=".png,.jpg,.jpeg,.tif,.tiff"
            className="hidden"
            onChange={(e) => pickFile(e.target.files?.[0] || null)}
          />
          {previewUrl ? (
            <div className="flex flex-col items-center gap-3">
              <img src={previewUrl} alt="preview" className="max-h-56 rounded border border-navy-600" />
              <div className="text-xs text-slate-300 flex items-center gap-2">
                <FileImage className="w-4 h-4 text-cyan-400" />
                {file?.name} ({((file?.size || 0) / 1024).toFixed(1)} KB)
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    pickFile(null);
                  }}
                  className="text-rose-400 hover:text-rose-300 ml-2"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>
          ) : (
            <div className="flex flex-col items-center gap-2 text-slate-400">
              <UploadCloud className="w-10 h-10 text-cyan-500/80" />
              <p className="text-sm font-medium text-slate-200">Drag &amp; drop thermal image or click to browse</p>
              <p className="text-[11px] text-slate-500">Supported: PNG, JPG, JPEG, TIFF • Integrity &amp; dimensions verified server-side</p>
            </div>
          )}
        </div>

        <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
          <input
            type="checkbox"
            checked={declaredSynthetic}
            onChange={(e) => setDeclaredSynthetic(e.target.checked)}
            className="rounded border-navy-600 bg-navy-950"
          />
          Mark this file as a <strong>synthetic / demonstration</strong> thermal image (disables radiometric temperature claim)
        </label>

        {uploading && (
          <div className="space-y-1.5">
            <div className="h-2 bg-navy-950 rounded-full overflow-hidden border border-navy-700">
              <div className="h-full bg-cyan-500 transition-all" style={{ width: `${progress}%` }} />
            </div>
            <div className="flex justify-between text-[11px] text-slate-400">
              <span>Uploading &amp; validating... {progress}%</span>
              <button
                type="button"
                onClick={() => abortRef.current?.abort()}
                className="text-rose-400 hover:underline"
              >
                Cancel upload
              </button>
            </div>
          </div>
        )}

        <div className="flex justify-end gap-2">
          <button onClick={handleUpload} disabled={uploading || !file || !inspectionId} className="ts-btn-primary">
            {uploading ? 'Validating...' : 'Upload & Validate Image'}
          </button>
        </div>
      </div>

      {uploaded && (
        <div className="ts-card p-5 space-y-3 border-emerald-500/40">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-emerald-300 text-sm font-semibold">
              <CheckCircle2 className="w-4 h-4" /> Image Validated &amp; Stored
            </div>
            <StatusBadge status={uploaded.data_kind} />
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
            <div><span className="text-slate-500 block">Dimensions</span>{uploaded.width} × {uploaded.height}</div>
            <div><span className="text-slate-500 block">Format</span>{uploaded.image_format}</div>
            <div><span className="text-slate-500 block">Channels</span>{uploaded.channels}</div>
            <div><span className="text-slate-500 block">Size</span>{(uploaded.file_size_bytes / 1024).toFixed(1)} KB</div>
          </div>
          {!uploaded.has_radiometric_data && (
            <NoticeBanner variant="warning">
              Absolute temperature measurements are unavailable for this image.
            </NoticeBanner>
          )}
          <div className="flex justify-end gap-2 pt-1">
            <button onClick={() => navigate(`/workspace/${uploaded.inspection_id}`)} className="ts-btn-primary">
              Open Image Workspace
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
