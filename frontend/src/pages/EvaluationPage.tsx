import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { api } from '../services/api';
import { ModelVersion } from '../types';
import { NoticeBanner, PageHeader } from '../components/UI';

export const EvaluationPage: React.FC = () => {
  const { data: models = [] } = useQuery<ModelVersion[]>({
    queryKey: ['ml-models'],
    queryFn: async () => (await api.get('/ml/models')).data,
  });

  const trained = models.filter((m) => m.is_trained && m.latest_evaluation);
  const [selectedId, setSelectedId] = useState('');
  const active = trained.find((m) => m.id === selectedId) || trained[0];
  const ev = active?.latest_evaluation;

  const compData = trained.map((m) => ({
    name: `${m.model_name?.slice(0, 14)} v${m.version}`,
    accuracy: m.latest_evaluation?.accuracy ?? 0,
    precision: m.latest_evaluation?.precision ?? 0,
    recall: m.latest_evaluation?.recall ?? 0,
    f1: m.latest_evaluation?.f1_score ?? 0,
    roc_auc: m.latest_evaluation?.roc_auc ?? 0,
  }));

  const rocData = ev?.roc_curve
    ? ev.roc_curve.fpr.map((fpr, i) => ({ fpr, tpr: ev.roc_curve!.tpr[i] }))
    : [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Model Evaluation & Comparison"
        subtitle="Held-out evaluation metrics computed from real test splits. Metrics are never fabricated; unavailable metrics are shown as N/A."
      />

      {trained.length === 0 ? (
        <div className="ts-card p-8 text-center text-xs text-slate-500">
          No evaluated models yet. Train a model in the Model Laboratory to inspect held-out metrics.
        </div>
      ) : (
        <>
          <div className="ts-card p-4">
            <h2 className="text-sm font-semibold text-slate-100 mb-3">Trained Model Comparison</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={compData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1f3154" />
                  <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <YAxis domain={[0, 1]} tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <Tooltip contentStyle={{ backgroundColor: '#0b1220', borderColor: '#1f3154', fontSize: 11 }} />
                  <Bar dataKey="accuracy" name="Accuracy" fill="#0ea5e9" />
                  <Bar dataKey="precision" name="Precision" fill="#6366f1" />
                  <Bar dataKey="recall" name="Recall" fill="#10b981" />
                  <Bar dataKey="f1" name="F1 Score" fill="#f59e0b" />
                  <Bar dataKey="roc_auc" name="ROC-AUC" fill="#f43f5e" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <label className="text-xs text-slate-400">Inspect model:</label>
            <select value={active?.id || ''} onChange={(e) => setSelectedId(e.target.value)} className="ts-input w-80">
              {trained.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.model_name} v{m.version} ({m.dataset_name})
                </option>
              ))}
            </select>
          </div>

          {ev && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-6 gap-3 font-mono text-xs">
                {[
                  ['Test Samples', ev.num_samples],
                  ['Accuracy', ev.accuracy ?? 'N/A'],
                  ['Precision', ev.precision ?? 'N/A'],
                  ['Recall', ev.recall ?? 'N/A'],
                  ['F1-Score', ev.f1_score ?? 'N/A'],
                  ['ROC-AUC', ev.roc_auc ?? 'N/A'],
                ].map(([k, v]) => (
                  <div key={String(k)} className="ts-card p-3">
                    <span className="text-slate-500 block font-sans text-[11px]">{k}</span>
                    <span className="text-lg text-slate-100">{v}</span>
                  </div>
                ))}
              </div>

              {ev.notes && <NoticeBanner variant="info">{ev.notes}</NoticeBanner>}

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {ev.confusion_matrix && (
                  <div className="ts-card p-4">
                    <h3 className="text-xs font-semibold text-slate-200 mb-3">Confusion Matrix (Held-out Split)</h3>
                    <table className="w-full text-center text-xs font-mono border border-navy-600">
                      <thead>
                        <tr className="bg-navy-950 text-slate-400">
                          <th className="p-2 border border-navy-600">Actual \ Pred</th>
                          {(ev.class_labels || []).map((lbl) => (
                            <th key={lbl} className="p-2 border border-navy-600">{lbl}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {ev.confusion_matrix.map((row, ri) => (
                          <tr key={ri}>
                            <td className="p-2 border border-navy-600 bg-navy-950 text-slate-400">{ev.class_labels?.[ri]}</td>
                            {row.map((val, ci) => (
                              <td
                                key={ci}
                                className={`p-3 border border-navy-600 font-semibold ${
                                  ri === ci ? 'bg-cyan-500/20 text-cyan-200' : 'text-slate-300'
                                }`}
                              >
                                {val}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {rocData.length > 0 && (
                  <div className="ts-card p-4">
                    <h3 className="text-xs font-semibold text-slate-200 mb-3">ROC Curve (AUC={ev.roc_auc})</h3>
                    <div className="h-52">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={rocData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1f3154" />
                          <XAxis dataKey="fpr" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                          <YAxis domain={[0, 1]} tick={{ fill: '#94a3b8', fontSize: 10 }} />
                          <Tooltip contentStyle={{ backgroundColor: '#0b1220', borderColor: '#1f3154', fontSize: 11 }} />
                          <Line type="monotone" dataKey="tpr" stroke="#06b6d4" strokeWidth={2} dot={false} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};
