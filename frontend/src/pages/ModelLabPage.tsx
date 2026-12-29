import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate, Link } from 'react-router-dom';
import { Play, BrainCircuit } from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { Dataset, ModelVersion } from '../types';
import { NoticeBanner, PageHeader, StatusBadge } from '../components/UI';

export const ModelLabPage: React.FC = () => {
  const qc = useQueryClient();
  const navigate = useNavigate();

  const { data: caps } = useQuery({
    queryKey: ['ml-caps'],
    queryFn: async () => (await api.get('/ml/capabilities')).data,
  });
  const { data: datasets = [] } = useQuery<Dataset[]>({
    queryKey: ['datasets'],
    queryFn: async () => (await api.get('/datasets')).data,
  });
  const { data: models = [] } = useQuery<ModelVersion[]>({
    queryKey: ['ml-models'],
    queryFn: async () => (await api.get('/ml/models')).data,
  });

  const [form, setForm] = useState({
    experiment_name: 'RF Motor Baseline Exp',
    model_name: 'RandomForest-ThermalFeatures',
    model_type: 'random_forest',
    dataset_id: '',
    n_estimators: 120,
    epochs: 6,
    test_size: 0.25,
    contamination: 0.15,
  });
  const [error, setError] = useState('');

  const trainMutation = useMutation({
    mutationFn: async () =>
      (await api.post('/ml/train', {
        experiment_name: form.experiment_name,
        model_name: form.model_name,
        model_type: form.model_type,
        dataset_id: form.dataset_id || datasets[0]?.id,
        hyperparameters: {
          n_estimators: form.n_estimators,
          epochs: form.epochs,
          test_size: form.test_size,
          contamination: form.contamination,
        },
      })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['experiments'] });
      qc.invalidateQueries({ queryKey: ['ml-models'] });
      navigate('/experiments');
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  const allOptions = [
    ...(caps?.classical_models || []).map((m: any) => ({ ...m, available: true })),
    ...(caps?.deep_models || []),
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Machine Learning Laboratory"
        subtitle="Train real classical ML and PyTorch deep learning models on validated datasets using group-aware train/test splitting."
        actions={
          <Link to="/datasets" className="ts-btn-secondary">Manage Datasets</Link>
        }
      />

      {error && <NoticeBanner variant="error">{error}</NoticeBanner>}
      {datasets.length === 0 && (
        <NoticeBanner variant="warning">
          No datasets available yet. Go to <Link to="/datasets" className="underline font-medium">Datasets</Link> to upload a dataset or generate the labeled synthetic demo dataset.
        </NoticeBanner>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          setError('');
          trainMutation.mutate();
        }}
        className="ts-card p-5 space-y-4"
      >
        <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
          <BrainCircuit className="w-4 h-4 text-cyan-400" /> Configure Training Run
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
          <div>
            <label className="ts-label">Dataset</label>
            <select
              value={form.dataset_id || datasets[0]?.id || ''}
              onChange={(e) => setForm({ ...form, dataset_id: e.target.value })}
              className="ts-input"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>{d.name} v{d.version} ({d.num_images} imgs)</option>
              ))}
            </select>
          </div>
          <div>
            <label className="ts-label">Model Architecture</label>
            <select
              value={form.model_type}
              onChange={(e) => {
                const t = e.target.value;
                setForm({ ...form, model_type: t, model_name: `${t}-model`, experiment_name: `${t} experiment` });
              }}
              className="ts-input"
            >
              {allOptions.map((m: any) => (
                <option key={m.id} value={m.id} disabled={!m.available}>
                  {m.label} ({m.task}){!m.available ? ' [PyTorch unavailable]' : ''}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="ts-label">Model Registry Name</label>
            <input required value={form.model_name} onChange={(e) => setForm({ ...form, model_name: e.target.value })} className="ts-input" />
          </div>
          <div>
            <label className="ts-label">Experiment Name</label>
            <input required value={form.experiment_name} onChange={(e) => setForm({ ...form, experiment_name: e.target.value })} className="ts-input" />
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div>
            <label className="ts-label">Test Split Fraction</label>
            <input type="number" step="0.05" min="0.15" max="0.4" value={form.test_size} onChange={(e) => setForm({ ...form, test_size: Number(e.target.value) })} className="ts-input" />
          </div>
          {(form.model_type === 'random_forest' || form.model_type === 'gradient_boosting' || form.model_type === 'isolation_forest') && (
            <div>
              <label className="ts-label">Estimators</label>
              <input type="number" min="20" max="400" value={form.n_estimators} onChange={(e) => setForm({ ...form, n_estimators: Number(e.target.value) })} className="ts-input" />
            </div>
          )}
          {form.model_type === 'isolation_forest' && (
            <div>
              <label className="ts-label">Contamination</label>
              <input type="number" step="0.05" min="0.01" max="0.4" value={form.contamination} onChange={(e) => setForm({ ...form, contamination: Number(e.target.value) })} className="ts-input" />
            </div>
          )}
          {(form.model_type === 'cnn_classifier' || form.model_type === 'conv_autoencoder') && (
            <div>
              <label className="ts-label">Epochs (CPU-friendly)</label>
              <input type="number" min="1" max="30" value={form.epochs} onChange={(e) => setForm({ ...form, epochs: Number(e.target.value) })} className="ts-input" />
            </div>
          )}
        </div>

        <div className="flex justify-end">
          <button type="submit" disabled={datasets.length === 0 || trainMutation.isPending} className="ts-btn-primary">
            <Play className="w-3.5 h-3.5" /> {trainMutation.isPending ? 'Launching...' : 'Start Background Training'}
          </button>
        </div>
      </form>

      {/* Trained Models Registry */}
      <div className="ts-card overflow-x-auto">
        <div className="px-4 py-3 border-b border-navy-600/70 flex justify-between items-center">
          <h2 className="text-sm font-semibold text-slate-100">Model Registry ({models.length})</h2>
          <Link to="/evaluation" className="text-xs text-cyan-400 hover:underline">Compare Metrics →</Link>
        </div>
        <table className="w-full text-xs text-left">
          <thead className="bg-navy-950/60 text-slate-400 uppercase text-[10px]">
            <tr>
              <th className="px-4 py-2.5">Model Name</th>
              <th className="px-4 py-2.5">Ver</th>
              <th className="px-4 py-2.5">Type</th>
              <th className="px-4 py-2.5">Dataset</th>
              <th className="px-4 py-2.5">Status</th>
              <th className="px-4 py-2.5">F1</th>
              <th className="px-4 py-2.5">ROC-AUC</th>
              <th className="px-4 py-2.5">Inference</th>
              <th className="px-4 py-2.5">Size</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-navy-700/70 font-mono">
            {models.length === 0 ? (
              <tr><td colSpan={9} className="px-4 py-8 text-center text-slate-500 font-sans">No models trained yet.</td></tr>
            ) : (
              models.map((mv) => (
                <tr key={mv.id} className="hover:bg-navy-800/40">
                  <td className="px-4 py-2 font-sans text-slate-100">{mv.model_name}</td>
                  <td className="px-4 py-2 text-cyan-300">v{mv.version}</td>
                  <td className="px-4 py-2 text-slate-300">{mv.model_type}</td>
                  <td className="px-4 py-2 font-sans text-slate-400">{mv.dataset_name || '—'}</td>
                  <td className="px-4 py-2"><StatusBadge status={mv.is_trained ? 'completed' : 'running'} /></td>
                  <td className="px-4 py-2">{mv.latest_evaluation?.f1_score ?? 'N/A'}</td>
                  <td className="px-4 py-2">{mv.latest_evaluation?.roc_auc ?? 'N/A'}</td>
                  <td className="px-4 py-2">{mv.avg_inference_ms != null ? `${mv.avg_inference_ms}ms` : '—'}</td>
                  <td className="px-4 py-2">{mv.artifact_size_bytes ? `${(mv.artifact_size_bytes / 1024).toFixed(0)}KB` : '—'}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
