import { useEffect, useMemo, useRef, useState } from 'react';
import { apiClient } from '../../utils/api';

interface Message {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  ts: number;
}

interface ZoningChatPanelProps {
  selectedApn: string | null;
  selectedProps: any | null;
}

export function ZoningChatPanel({ selectedApn, selectedProps }: ZoningChatPanelProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [parcelPending, setParcelPending] = useState<boolean>(false);
  const listRef = useRef<HTMLDivElement>(null);

  // Auto-scroll on new message
  useEffect(() => {
    if (listRef.current) {
      listRef.current.scrollTop = listRef.current.scrollHeight;
    }
  }, [messages.length]);

  const header = useMemo(() => {
    const apnText = selectedApn ? `APN ${selectedApn}` : 'No parcel selected';
    return apnText;
  }, [selectedApn]);

  // When parcel selection changes, mark that parcel context should be sent once
  useEffect(() => {
    if (selectedApn) {
      setParcelPending(true);
      // reset session so backend knows to attach new parcel
      setSessionId(null);
    }
  }, [selectedApn]);

  async function send() {
    const text = input.trim();
    if (!text) return;
    setInput('');

    const userMsg: Message = {
      id: crypto.randomUUID(),
      role: 'user',
      content: text,
      ts: Date.now(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);

    try {
      // Build payload: send parcel context only once after selection
      const payload: any = { question: text };
      if (sessionId) payload.session_id = sessionId;
      if (parcelPending && selectedApn) {
        payload.apn = selectedApn;
        payload.context = selectedProps ?? {};
      }
      const res = await apiClient.zoningRagAsk(payload);
      const answer = (res as any)?.answer || 'No answer available.';
      const returnedSessionId = (res as any)?.session_id || null;
      if (returnedSessionId && !sessionId) {
        setSessionId(returnedSessionId);
      }
      // After first send with parcel, mark as sent
      if (parcelPending) setParcelPending(false);
      const assistantMsg: Message = {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: answer,
        ts: Date.now(),
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err: any) {
      const assistantMsg: Message = {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: `Backend not available yet. (Error: ${err?.message || err})` ,
        ts: Date.now(),
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } finally {
      setLoading(false);
    }
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void send();
    }
  }

  return (
    <div className="flex flex-col h-full">
      <div className="px-3 py-2 border-b border-[#1a2f4d] text-sm text-[#D8E2F0]/80">
        Zoning RAG Chat — {header}
      </div>
      <div ref={listRef} className="flex-1 overflow-auto p-3 space-y-2 bg-[#0B1E39]">
        {messages.length === 0 && (
          <div className="text-xs text-[#D8E2F0]/60">
            Ask zoning questions. If you select a parcel on the Map tab, its APN and properties are sent as context.
          </div>
        )}
        {messages.map((m) => (
          <div key={m.id} className={`p-2 rounded-lg border ${m.role === 'user' ? 'bg-[#0F1F3D] border-[#1a2f4d] text-[#D8E2F0]' : 'bg-[#0A1630] border-[#1a2f4d] text-[#D8E2F0]/90'}`}>
            <div className="text-[10px] opacity-60 mb-1">{m.role === 'user' ? 'You' : 'Assistant'}</div>
            <div className="text-xs whitespace-pre-wrap">{m.content}</div>
          </div>
        ))}
      </div>
      <div className="p-3 border-t border-[#1a2f4d] flex items-center gap-2">
        <input
          className="flex-1 h-9 rounded-lg bg-[#0F1F3D] border border-[#1a2f4d] px-3 text-sm text-[#D8E2F0] outline-none"
          placeholder={selectedApn ? `Ask about parcel ${selectedApn}...` : 'Ask a zoning question...'}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          disabled={loading}
        />
        <button
          className={`h-9 px-3 rounded-lg border ${loading ? 'opacity-60 cursor-not-allowed' : ''} border-[#4FFFA7] text-[#4FFFA7]`}
          onClick={() => void send()}
          disabled={loading}
        >
          {loading ? 'Sending…' : 'Send'}
        </button>
      </div>
    </div>
  );
}
