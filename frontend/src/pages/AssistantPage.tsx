import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Send, MessageSquareCode, Trash2, Database } from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { AssistantConversation, Equipment, Inspection } from '../types';
import { NoticeBanner, PageHeader } from '../components/UI';

const QUICK_PROMPTS = [
  'Summarise this inspection.',
  'Explain the anomaly score and limitations.',
  'What features influenced the result?',
  'Find equipment with pending reviews.',
  'Compare this inspection with the previous inspection.',
];

export const AssistantPage: React.FC = () => {
  const qc = useQueryClient();
  const { data: conversations = [] } = useQuery<AssistantConversation[]>({
    queryKey: ['assistant-convs'],
    queryFn: async () => (await api.get('/assistant/conversations')).data,
  });
  const { data: inspections = [] } = useQuery<Inspection[]>({
    queryKey: ['inspections'],
    queryFn: async () => (await api.get('/inspections')).data,
  });
  const { data: equipmentList = [] } = useQuery<Equipment[]>({
    queryKey: ['equipment'],
    queryFn: async () => (await api.get('/equipment')).data,
  });

  const [activeConvId, setActiveConvId] = useState<string>('');
  const [inspectionId, setInspectionId] = useState<string>('');
  const [equipmentId, setEquipmentId] = useState<string>('');
  const [input, setInput] = useState('');
  const [error, setError] = useState('');

  const activeConv = conversations.find((c) => c.id === activeConvId) || conversations[0];

  const sendMutation = useMutation({
    mutationFn: async (text: string) =>
      (await api.post('/assistant/chat', {
        message: text,
        conversation_id: activeConvId || undefined,
        inspection_id: inspectionId || undefined,
        equipment_id: equipmentId || undefined,
      })).data,
    onSuccess: (msg) => {
      setActiveConvId(msg.conversation_id);
      setInput('');
      setError('');
      qc.invalidateQueries({ queryKey: ['assistant-convs'] });
    },
    onError: (err) => setError(extractErrorMessage(err)),
  });

  const deleteConv = useMutation({
    mutationFn: async (id: string) => api.delete(`/assistant/conversations/${id}`),
    onSuccess: () => {
      setActiveConvId('');
      qc.invalidateQueries({ queryKey: ['assistant-convs'] });
    },
  });

  const handleSend = (text?: string) => {
    const q = (text ?? input).trim();
    if (!q) return;
    sendMutation.mutate(q);
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="AI Inspection Assistant"
        subtitle="Grounded strictly in actual database inspection records, features, model outputs, comparisons, and engineer review notes."
      />

      <NoticeBanner variant="warning">
        AI-generated summaries are informational and must be reviewed by a qualified engineer. If data is missing from the database,
        the assistant will refuse to fabricate values.
      </NoticeBanner>
      {error && <NoticeBanner variant="error">{error}</NoticeBanner>}

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4 min-h-[540px]">
        {/* History + Context Picker */}
        <div className="ts-card p-4 flex flex-col gap-4">
          <div className="space-y-2.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Grounding Context</h3>
            <div>
              <label className="ts-label">Inspection Record</label>
              <select value={inspectionId} onChange={(e) => setInspectionId(e.target.value)} className="ts-input text-xs">
                <option value="">None (global query)</option>
                {inspections.map((i) => (
                  <option key={i.id} value={i.id}>{i.inspection_code} — {i.equipment_name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="ts-label">Equipment (optional)</label>
              <select value={equipmentId} onChange={(e) => setEquipmentId(e.target.value)} className="ts-input text-xs">
                <option value="">None</option>
                {equipmentList.map((eq) => (
                  <option key={eq.id} value={eq.id}>{eq.asset_tag} — {eq.name}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto space-y-1.5 border-t border-navy-700 pt-3">
            <div className="flex items-center justify-between mb-1">
              <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Conversations</span>
              <button onClick={() => setActiveConvId('')} className="text-[10px] text-cyan-400 hover:underline">+ New</button>
            </div>
            {conversations.map((c) => (
              <div
                key={c.id}
                onClick={() => setActiveConvId(c.id)}
                className={`p-2 rounded border text-xs cursor-pointer flex items-center justify-between gap-2 ${
                  activeConv?.id === c.id
                    ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-200'
                    : 'bg-navy-950 border-navy-700 text-slate-300 hover:border-navy-500'
                }`}
              >
                <span className="truncate">{c.title}</span>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    deleteConv.mutate(c.id);
                  }}
                  className="text-slate-500 hover:text-rose-400"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Chat Area */}
        <div className="ts-card lg:col-span-3 flex flex-col overflow-hidden">
          <div className="px-4 py-2.5 border-b border-navy-600/70 flex items-center justify-between text-xs">
            <div className="flex items-center gap-2 text-slate-200 font-medium">
              <MessageSquareCode className="w-4 h-4 text-cyan-400" />
              {activeConv ? activeConv.title : 'New Grounded Query'}
            </div>
            <div className="flex items-center gap-1.5 text-[10px] font-mono text-slate-400">
              <Database className="w-3 h-3 text-cyan-400" />
              {inspectionId ? `Context: ${inspections.find((i) => i.id === inspectionId)?.inspection_code}` : 'Global DB scope'}
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {(!activeConv || activeConv.messages.length === 0) ? (
              <div className="h-full flex flex-col items-center justify-center text-center gap-4 py-8">
                <p className="text-xs text-slate-400 max-w-md">
                  Select an inspection record on the left (optional) and ask a question grounded in real stored records.
                </p>
                <div className="flex flex-wrap justify-center gap-2 max-w-xl">
                  {QUICK_PROMPTS.map((qp) => (
                    <button
                      key={qp}
                      onClick={() => handleSend(qp)}
                      className="text-[11px] bg-navy-950 hover:bg-navy-800 border border-navy-600 rounded-full px-3 py-1.5 text-slate-300 transition-colors"
                    >
                      {qp}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              activeConv.messages.map((m) => (
                <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div
                    className={`max-w-2xl rounded-lg px-4 py-3 text-xs leading-relaxed whitespace-pre-wrap ${
                      m.role === 'user'
                        ? 'bg-cyan-600/25 border border-cyan-500/40 text-slate-100'
                        : 'bg-navy-950 border border-navy-700 text-slate-200'
                    }`}
                  >
                    <div>{m.content}</div>
                    {m.role === 'assistant' && (
                      <div className="mt-2.5 pt-2 border-t border-navy-700/80 flex flex-wrap items-center gap-1.5">
                        <span className="text-[10px] font-mono text-slate-500">provider: {m.provider_used}</span>
                        {(m.source_references || []).map((sr, i) => (
                          <span
                            key={i}
                            className="text-[10px] font-mono bg-navy-800 border border-navy-600 text-cyan-300 px-1.5 py-0.5 rounded"
                          >
                            {sr.type}: {sr.label}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="p-3 border-t border-navy-600/70 flex gap-2"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about this inspection, anomalies, features, or pending reviews..."
              className="ts-input"
              disabled={sendMutation.isPending}
            />
            <button type="submit" disabled={sendMutation.isPending || !input.trim()} className="ts-btn-primary">
              <Send className="w-3.5 h-3.5" /> {sendMutation.isPending ? 'Thinking...' : 'Send'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
