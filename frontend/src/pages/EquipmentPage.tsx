import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Plus, Search, Trash2, Edit, ExternalLink, X } from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { Equipment } from '../types';
import { EmptyState, NoticeBanner, PageHeader, StatusBadge } from '../components/UI';

const CATEGORIES = [
  { value: 'electric_motor', label: 'Electric Motor' },
  { value: 'transformer', label: 'Transformer' },
  { value: 'solar_panel', label: 'Solar Panel' },
  { value: 'industrial_machinery', label: 'Industrial Machinery' },
  { value: 'electrical_panel', label: 'Electrical Panel' },
  { value: 'other', label: 'Other' },
];

const emptyForm = {
  asset_tag: '',
  name: '',
  category: 'electric_motor',
  manufacturer: '',
  model_number: '',
  location: '',
  installation_date: '',
  inspection_frequency: 'monthly',
  description: '',
  notes: '',
};

export const EquipmentPage: React.FC = () => {
  const qc = useQueryClient();
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('all');
  const [locationFilter, setLocationFilter] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Equipment | null>(null);
  const [form, setForm] = useState(emptyForm);
  const [error, setError] = useState('');

  const { data: items = [], isLoading } = useQuery<Equipment[]>({
    queryKey: ['equipment', search, category, locationFilter],
    queryFn: async () =>
      (
        await api.get('/equipment', {
          params: {
            search: search || undefined,
            category: category !== 'all' ? category : undefined,
            location: locationFilter || undefined,
          },
        })
      ).data,
  });

  const saveMutation = useMutation({
    mutationFn: async () => {
      const payload = {
        ...form,
        installation_date: form.installation_date || null,
      };
      if (editing) {
        return api.put(`/equipment/${editing.id}`, payload);
      }
      return api.post('/equipment', payload);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['equipment'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
      setModalOpen(false);
      setEditing(null);
      setForm(emptyForm);
      setError('');
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: async (id: string) => api.delete(`/equipment/${id}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['equipment'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });

  const openCreate = () => {
    setEditing(null);
    setForm(emptyForm);
    setError('');
    setModalOpen(true);
  };

  const openEdit = (eq: Equipment) => {
    setEditing(eq);
    setForm({
      asset_tag: eq.asset_tag,
      name: eq.name,
      category: eq.category,
      manufacturer: eq.manufacturer || '',
      model_number: eq.model_number || '',
      location: eq.location,
      installation_date: eq.installation_date || '',
      inspection_frequency: eq.inspection_frequency || '',
      description: eq.description || '',
      notes: eq.notes || '',
    });
    setError('');
    setModalOpen(true);
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Equipment Registry"
        subtitle="Manage industrial assets tracked across thermal inspections. Anomaly scores do not label assets as defective."
        actions={
          <button onClick={openCreate} className="ts-btn-primary">
            <Plus className="w-4 h-4" /> Register Equipment
          </button>
        }
      />

      {/* Filters */}
      <div className="ts-card p-3.5 grid grid-cols-1 md:grid-cols-4 gap-3">
        <div className="relative md:col-span-2">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by name, asset tag, manufacturer..."
            className="ts-input pl-9"
          />
        </div>
        <select value={category} onChange={(e) => setCategory(e.target.value)} className="ts-input">
          <option value="all">All Categories</option>
          {CATEGORIES.map((c) => (
            <option key={c.value} value={c.value}>{c.label}</option>
          ))}
        </select>
        <input
          value={locationFilter}
          onChange={(e) => setLocationFilter(e.target.value)}
          placeholder="Filter by location..."
          className="ts-input"
        />
      </div>

      {/* Table */}
      {isLoading ? (
        <div className="ts-card p-8 text-center text-xs text-slate-400">Loading equipment...</div>
      ) : items.length === 0 ? (
        <EmptyState
          title="No equipment registered"
          description="Register an electric motor, transformer, solar panel array, or industrial asset to begin inspections."
          action={
            <button onClick={openCreate} className="ts-btn-primary">
              <Plus className="w-4 h-4" /> Register First Asset
            </button>
          }
        />
      ) : (
        <div className="ts-card overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-navy-950/60 text-slate-400 uppercase text-[10px] tracking-wider">
              <tr>
                <th className="px-4 py-2.5">Asset Tag</th>
                <th className="px-4 py-2.5">Name</th>
                <th className="px-4 py-2.5">Category</th>
                <th className="px-4 py-2.5">Location</th>
                <th className="px-4 py-2.5">Inspections</th>
                <th className="px-4 py-2.5">Latest Workflow Status</th>
                <th className="px-4 py-2.5">Engineer</th>
                <th className="px-4 py-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-700/70">
              {items.map((eq) => (
                <tr key={eq.id} className="hover:bg-navy-800/50">
                  <td className="px-4 py-2.5 font-mono text-cyan-300">{eq.asset_tag}</td>
                  <td className="px-4 py-2.5 font-medium text-slate-100">{eq.name}</td>
                  <td className="px-4 py-2.5 capitalize text-slate-300">{eq.category.replace(/_/g, ' ')}</td>
                  <td className="px-4 py-2.5 text-slate-300">{eq.location}</td>
                  <td className="px-4 py-2.5 font-mono text-slate-200">{eq.inspection_count}</td>
                  <td className="px-4 py-2.5">
                    {eq.latest_anomaly_status ? <StatusBadge status={eq.latest_anomaly_status} /> : <span className="text-slate-500">—</span>}
                  </td>
                  <td className="px-4 py-2.5 text-slate-400">{eq.assigned_engineer_name || '—'}</td>
                  <td className="px-4 py-2.5 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <Link
                        to={`/equipment/${eq.id}`}
                        className="p-1.5 rounded hover:bg-navy-700 text-cyan-400"
                        title="View details"
                      >
                        <ExternalLink className="w-3.5 h-3.5" />
                      </Link>
                      <button
                        onClick={() => openEdit(eq)}
                        className="p-1.5 rounded hover:bg-navy-700 text-slate-300"
                        title="Edit"
                      >
                        <Edit className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => {
                          if (window.confirm(`Delete "${eq.name}" and all linked inspections?`)) {
                            deleteMutation.mutate(eq.id);
                          }
                        }}
                        className="p-1.5 rounded hover:bg-red-900/50 text-rose-400"
                        title="Delete"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
          <div className="w-full max-w-xl ts-card p-6 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold text-slate-100">
                {editing ? 'Edit Equipment Record' : 'Register New Equipment'}
              </h2>
              <button onClick={() => setModalOpen(false)} className="text-slate-400 hover:text-slate-100">
                <X className="w-4 h-4" />
              </button>
            </div>
            {error && <div className="mb-3"><NoticeBanner variant="error">{error}</NoticeBanner></div>}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                saveMutation.mutate();
              }}
              className="space-y-3"
            >
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="ts-label">Asset Tag / ID *</label>
                  <input
                    required
                    disabled={!!editing}
                    value={form.asset_tag}
                    onChange={(e) => setForm({ ...form, asset_tag: e.target.value })}
                    className="ts-input disabled:opacity-60"
                    placeholder="MTR-BAY2-001"
                  />
                </div>
                <div>
                  <label className="ts-label">Category *</label>
                  <select
                    value={form.category}
                    onChange={(e) => setForm({ ...form, category: e.target.value })}
                    className="ts-input"
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c.value} value={c.value}>{c.label}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div>
                <label className="ts-label">Equipment Name *</label>
                <input
                  required
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  className="ts-input"
                  placeholder="Cooling Pump Drive Motor #2"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="ts-label">Manufacturer</label>
                  <input
                    value={form.manufacturer}
                    onChange={(e) => setForm({ ...form, manufacturer: e.target.value })}
                    className="ts-input"
                    placeholder="Siemens / ABB"
                  />
                </div>
                <div>
                  <label className="ts-label">Model Number</label>
                  <input
                    value={form.model_number}
                    onChange={(e) => setForm({ ...form, model_number: e.target.value })}
                    className="ts-input"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="ts-label">Location *</label>
                  <input
                    required
                    value={form.location}
                    onChange={(e) => setForm({ ...form, location: e.target.value })}
                    className="ts-input"
                    placeholder="Plant Bay 2, Floor 1"
                  />
                </div>
                <div>
                  <label className="ts-label">Installation Date</label>
                  <input
                    type="date"
                    value={form.installation_date}
                    onChange={(e) => setForm({ ...form, installation_date: e.target.value })}
                    className="ts-input"
                  />
                </div>
              </div>
              <div>
                <label className="ts-label">Inspection Frequency</label>
                <input
                  value={form.inspection_frequency}
                  onChange={(e) => setForm({ ...form, inspection_frequency: e.target.value })}
                  className="ts-input"
                  placeholder="Monthly / Quarterly"
                />
              </div>
              <div>
                <label className="ts-label">Description</label>
                <textarea
                  rows={2}
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  className="ts-input"
                />
              </div>
              <div>
                <label className="ts-label">Notes</label>
                <textarea
                  rows={2}
                  value={form.notes}
                  onChange={(e) => setForm({ ...form, notes: e.target.value })}
                  className="ts-input"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setModalOpen(false)} className="ts-btn-secondary">
                  Cancel
                </button>
                <button type="submit" disabled={saveMutation.isPending} className="ts-btn-primary">
                  {saveMutation.isPending ? 'Saving...' : editing ? 'Save Changes' : 'Register Equipment'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
