import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Database, Sparkles, Upload } from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { Dataset } from '../types';
import { NoticeBanner, PageHeader, StatusBadge } from '../components/UI';

export const DatasetsPage: React.FC = () => {
  const qc = useQueryClient();
  const { data: datasets = [] } = useQuery<Dataset[]>({
    queryKey: ['datasets'],
    queryFn: async () => (await api.get('/datasets')).data,
  });

  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [uploadForm, setUploadForm] = useState({
    name: '',
    version: '1.0.0',
    source: '',
    license_info: '',
    description: '',
    is_synthetic: false,
    has_radiometric_temp: false,
  });
  const [zipFile, setZipFile] = useState<File | null>(null);

  const demoMutation = useMutation({
    mutationFn: async () =>
      (await api.post<Dataset>('/datasets/generate-demo', {
        name: 'ThermoSight Synthetic Motor Demo',
        version: '1.0.0',
        samples_per_class: 36,
      })).data,
    onSuccess: (ds) => {
      qc.invalidateQueries({ queryKey: ['datasets'] });
      setInfo(`Synthetic demo dataset "${ds.name}" ready (${ds.num_images} images, group-aware asset IDs).`);
      setError('');
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  const uploadMutation = useMutation({
    mutationFn: async () => {
      if (!zipFile) throw new Error('Select a .zip archive containing thermal images.');
      const fd = new FormData();
      Object.entries(uploadForm).forEach(([k, v]) => fd.append(k, String(v)));
      fd.append('archive', zipFile);
      return (await api.post<Dataset>('/datasets/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } })).data;
    },
    onSuccess: (ds) => {
      qc.invalidateQueries({ queryKey: ['datasets'] });
      setInfo(`Dataset "${ds.name} v${ds.version}" uploaded and validated (${ds.num_images} images).`);
      setZipFile(null);
      setError('');
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title="Dataset Management & Provenance"
        subtitle="Track dataset source, licence, class distribution, duplicate/quality checks, and group-aware train/test splitting."
        actions={
          <button onClick={() => demoMutation.mutate()} disabled={demoMutation.isPending} className="ts-btn-secondary">
            <Sparkles className="w-3.5 h-3.5 text-purple-400" />
            {demoMutation.isPending ? 'Generating...' : 'Generate Synthetic Demo Dataset'}
          </button>
        }
      />

      {error && <NoticeBanner variant="error">{error}</NoticeBanner>}
      {info && <NoticeBanner variant="info">{info}</NoticeBanner>}

      <NoticeBanner variant="warning">
        Scientific Integrity: Only upload licensed datasets with documented provenance. The optional synthetic demo dataset
        is programmatically generated solely to verify the software pipeline — it does NOT represent real industrial failure data.
      </NoticeBanner>

      {/* Upload Form */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          uploadMutation.mutate();
        }}
        className="ts-card p-5 space-y-3"
      >
        <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
          <Upload className="w-4 h-4 text-cyan-400" /> Upload Documented Dataset (.zip)
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <input required placeholder="Dataset name *" value={uploadForm.name} onChange={(e) => setUploadForm({ ...uploadForm, name: e.target.value })} className="ts-input" />
          <input required placeholder="Version (e.g., 1.0.0)" value={uploadForm.version} onChange={(e) => setUploadForm({ ...uploadForm, version: e.target.value })} className="ts-input" />
          <input required placeholder="Original source / citation *" value={uploadForm.source} onChange={(e) => setUploadForm({ ...uploadForm, source: e.target.value })} className="ts-input" />
          <input required placeholder="Licence (e.g., CC-BY-4.0) *" value={uploadForm.license_info} onChange={(e) => setUploadForm({ ...uploadForm, license_info: e.target.value })} className="ts-input" />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-4 text-xs text-slate-300">
            <input type="file" accept=".zip" onChange={(e) => setZipFile(e.target.files?.[0] || null)} className="text-xs text-slate-300" />
            <label className="flex items-center gap-1.5">
              <input type="checkbox" checked={uploadForm.is_synthetic} onChange={(e) => setUploadForm({ ...uploadForm, is_synthetic: e.target.checked })} />
              Synthetic
            </label>
            <label className="flex items-center gap-1.5">
              <input type="checkbox" checked={uploadForm.has_radiometric_temp} onChange={(e) => setUploadForm({ ...uploadForm, has_radiometric_temp: e.target.checked })} />
              Radiometric Temp
            </label>
          </div>
          <button type="submit" disabled={uploadMutation.isPending || !zipFile} className="ts-btn-primary">
            {uploadMutation.isPending ? 'Validating...' : 'Upload & Run Quality Checks'}
          </button>
        </div>
      </form>

      {/* Dataset List */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {datasets.map((ds) => {
          const qr = ds.quality_report || {};
          return (
            <div key={ds.id} className="ts-card p-5 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <Database className="w-4 h-4 text-cyan-400" />
                    <h3 className="text-sm font-semibold text-slate-100">{ds.name} <span className="font-mono text-xs text-slate-400">v{ds.version}</span></h3>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">{ds.source}</p>
                </div>
                <StatusBadge status={ds.is_synthetic ? 'synthetic_demo' : 'valid'} />
              </div>

              <div className="grid grid-cols-3 gap-2 text-xs font-mono bg-navy-950 p-2.5 rounded border border-navy-700">
                <div><span className="text-slate-500 block">Images</span>{ds.num_images}</div>
                <div><span className="text-slate-500 block">Split</span>{ds.split_strategy}</div>
                <div><span className="text-slate-500 block">Duplicates</span>{qr.duplicate_count ?? 0}</div>
              </div>

              <div className="text-xs">
                <span className="text-slate-500">Classes: </span>
                <span className="font-mono text-slate-200">
                  {Object.entries(ds.class_distribution).map(([k, v]) => `${k}: ${v}`).join(' · ') || 'Unlabelled'}
                </span>
              </div>
              <div className="text-[11px] text-slate-400">
                <strong>Licence:</strong> {ds.license_info}
              </div>
              {qr.split_leakage_warning && (
                <NoticeBanner variant="warning">{qr.split_leakage_warning}</NoticeBanner>
              )}
              {ds.limitations && (
                <p className="text-[11px] text-slate-500 italic">{ds.limitations}</p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
