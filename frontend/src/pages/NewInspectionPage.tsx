import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api, extractErrorMessage } from '../services/api';
import { Equipment } from '../types';
import { NoticeBanner, PageHeader } from '../components/UI';

export const NewInspectionPage: React.FC = () => {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const { data: equipmentList = [] } = useQuery<Equipment[]>({
    queryKey: ['equipment'],
    queryFn: async () => (await api.get('/equipment')).data,
  });

  const [form, setForm] = useState({
    equipment_id: params.get('equipment_id') || '',
    camera_device: '',
    operating_state: 'Normal load',
    environmental_conditions: '',
    notes: '',
  });
  const [error, setError] = useState('');

  const createMutation = useMutation({
    mutationFn: async () => (await api.post('/inspections', form)).data,
    onSuccess: (insp) => {
      qc.invalidateQueries({ queryKey: ['inspections'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
      navigate(`/upload?inspection_id=${insp.id}`);
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  return (
    <div className="max-w-2xl space-y-5">
      <PageHeader
        title="Start New Inspection"
        subtitle="Create an inspection record linked to registered equipment, then upload a thermal image."
      />

      {equipmentList.length === 0 && (
        <NoticeBanner variant="warning">
          No equipment registered yet.{' '}
          <Link to="/equipment" className="underline font-medium">Register an asset first</Link> before starting an inspection.
        </NoticeBanner>
      )}
      {error && <NoticeBanner variant="error">{error}</NoticeBanner>}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!form.equipment_id) {
            setError('Please select an equipment asset.');
            return;
          }
          createMutation.mutate();
        }}
        className="ts-card p-6 space-y-4"
      >
        <div>
          <label className="ts-label">Equipment Asset *</label>
          <select
            required
            value={form.equipment_id}
            onChange={(e) => setForm({ ...form, equipment_id: e.target.value })}
            className="ts-input"
          >
            <option value="">Select equipment...</option>
            {equipmentList.map((eq) => (
              <option key={eq.id} value={eq.id}>
                {eq.asset_tag} — {eq.name} ({eq.location})
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="ts-label">Camera / Device Info</label>
            <input
              value={form.camera_device}
              onChange={(e) => setForm({ ...form, camera_device: e.target.value })}
              className="ts-input"
              placeholder="e.g., FLIR E8-XT (uncalibrated export)"
            />
          </div>
          <div>
            <label className="ts-label">Equipment Operating State</label>
            <input
              value={form.operating_state}
              onChange={(e) => setForm({ ...form, operating_state: e.target.value })}
              className="ts-input"
              placeholder="e.g., Full load, 85% duty"
            />
          </div>
        </div>

        <div>
          <label className="ts-label">Environmental Conditions</label>
          <input
            value={form.environmental_conditions}
            onChange={(e) => setForm({ ...form, environmental_conditions: e.target.value })}
            className="ts-input"
            placeholder="e.g., Ambient ~26°C, indoor, dry, minimal airflow"
          />
        </div>

        <div>
          <label className="ts-label">Inspection Notes</label>
          <textarea
            rows={3}
            value={form.notes}
            onChange={(e) => setForm({ ...form, notes: e.target.value })}
            className="ts-input"
            placeholder="Record viewing angle, distance, or visual observations..."
          />
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Link to="/" className="ts-btn-secondary">Cancel</Link>
          <button type="submit" disabled={createMutation.isPending || equipmentList.length === 0} className="ts-btn-primary">
            {createMutation.isPending ? 'Creating...' : 'Create & Proceed to Upload'}
          </button>
        </div>
      </form>
    </div>
  );
};
