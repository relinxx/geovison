import { useEffect, useMemo, useRef, useState } from 'react';
import { apiClient } from '../../utils/api';
import { Send, Bot, User, Loader2, MessageSquare, Tag } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface Message {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  ts: number;
}

interface ZoningChatPanelProps {
  selectedApn: string | null;
  selectedProps: any | null;
  autoQueryTrigger?: number;
}

export function ZoningChatPanel({ selectedApn, selectedProps, autoQueryTrigger = 0 }: ZoningChatPanelProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [parcelPending, setParcelPending] = useState<boolean>(false);
  const listRef = useRef<HTMLDivElement>(null);
  const hasAutoQueried = useRef<number>(0);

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

  // Auto-query zoning agent when trigger changes
  useEffect(() => {
    if (autoQueryTrigger > 0 && autoQueryTrigger !== hasAutoQueried.current && selectedApn && selectedProps) {
      hasAutoQueried.current = autoQueryTrigger;
      const autoQuestion = `What are the zoning regulations and requirements for this parcel? Please provide information about allowed uses, restrictions, height limits, lot size requirements, and any special conditions.`;
      void sendAutoQuery(autoQuestion);
    }
  }, [autoQueryTrigger, selectedApn, selectedProps]);

  async function sendAutoQuery(question: string) {
    setLoading(true);
    
    // Add system message to show we're fetching
    const systemMsg: Message = {
      id: crypto.randomUUID(),
      role: 'system',
      content: `Fetching zoning information for parcel ${selectedApn}...`,
      ts: Date.now(),
    };
    setMessages((prev) => [...prev, systemMsg]);

    try {
      const payload: any = { question };
      if (sessionId) payload.session_id = sessionId;
      if (selectedApn) {
        payload.apn = selectedApn;
        payload.context = selectedProps ?? {};
      }
      
      const res = await apiClient.zoningRagAsk(payload);
      const answer = (res as any)?.answer || 'No answer available.';
      const returnedSessionId = (res as any)?.session_id || null;
      const citations = (res as any)?.citations || [];
      
      if (returnedSessionId && !sessionId) {
        setSessionId(returnedSessionId);
      }
      
      if (parcelPending) setParcelPending(false);
      
      // Remove system message and add assistant response
      setMessages((prev) => {
        const filtered = prev.filter(m => m.id !== systemMsg.id);
        return [...filtered, {
          id: crypto.randomUUID(),
          role: 'assistant',
          content: answer,
          ts: Date.now(),
        }];
      });
    } catch (err: any) {
      setMessages((prev) => {
        const filtered = prev.filter(m => m.id !== systemMsg.id);
        return [...filtered, {
          id: crypto.randomUUID(),
          role: 'assistant',
          content: `Unable to fetch zoning information. Error: ${err?.message || err}. Please try asking a question manually.`,
          ts: Date.now(),
        }];
      });
    } finally {
      setLoading(false);
    }
  }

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
      const rawMsg = (err && (err.detail || err.message)) ? String(err.detail || err.message) : String(err);
      const isOpenAIKeyMisconfig =
        rawMsg.includes('invalid OPENAI_API_KEY') ||
        rawMsg.includes('OpenAI authentication failed') ||
        rawMsg.includes('invalid_api_key');

      const assistantMsg: Message = {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: isOpenAIKeyMisconfig
          ? 'Zoning assistant is unavailable because the backend OpenAI key is missing/invalid. Fix `backend/agent/zoning_agent/.env` (OPENAI_API_KEY) and restart the backend.'
          : `Request failed. (Error: ${rawMsg})`,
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

  // Check if parcel is selected (for context display)
  const selectedParcelInfo = useMemo(() => {
    return !!(selectedApn && selectedProps);
  }, [selectedApn, selectedProps]);

  return (
    <div className="flex flex-col h-full bg-gradient-to-b from-[#0B1E39] to-[#0A1630] overflow-hidden">
      {/* Header */}
      <div className="flex-shrink-0 px-6 py-4 border-b border-[#1a2f4d] bg-gradient-to-r from-[#0F1F3D] to-[#0A1630] backdrop-blur-sm">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#4FFFA7]/20 to-[#3BC7F5]/20 flex items-center justify-center border border-[#4FFFA7]/30">
              <MessageSquare className="w-5 h-5 text-[#4FFFA7]" />
            </div>
            <div>
              <h3 className="text-base font-bold text-[#D8E2F0]">Zoning RAG Assistant</h3>
              <p className="text-xs text-[#D8E2F0]/60 mt-0.5">
                Ask questions about zoning regulations
              </p>
            </div>
          </div>
        </div>

        {/* Parcel Tag Badge */}
        {selectedApn && selectedProps && (
          <div className="relative group">
            <div className="px-4 py-3 rounded-xl bg-gradient-to-r from-[#4FFFA7]/20 via-[#3BC7F5]/20 to-[#4FFFA7]/20 border-2 border-[#4FFFA7]/40 shadow-lg backdrop-blur-sm">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3 flex-1">
                  <div className="w-10 h-10 rounded-lg bg-[#4FFFA7]/30 flex items-center justify-center border border-[#4FFFA7]/50">
                    <Tag className="w-5 h-5 text-[#4FFFA7]" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span className="text-xs font-semibold text-[#4FFFA7] uppercase tracking-wider">Tagged Parcel</span>
                      <span className="w-1.5 h-1.5 rounded-full bg-[#4FFFA7] animate-pulse"></span>
                    </div>
                    <div className="text-sm font-mono font-bold text-[#3BC7F5] truncate">
                      APN: {selectedApn}
                    </div>
                    {selectedProps.ZONING_CODE && (
                      <div className="text-xs text-[#D8E2F0]/70 mt-0.5">
                        Zone: <span className="text-[#4FFFA7] font-semibold">{selectedProps.ZONING_CODE}</span>
                        {selectedProps.JURISDICTION && (
                          <span className="ml-2">• {selectedProps.JURISDICTION}</span>
                        )}
                      </div>
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-2 ml-3">
                  {selectedProps.xgb_risk_score !== undefined && (
                    <div className="px-2 py-1 rounded-lg bg-[#0B1E39] border border-[#1a2f4d]">
                      <div className="text-[10px] text-[#D8E2F0]/60">Risk</div>
                      <div className="text-xs font-bold text-[#ef4444]">
                        {selectedProps.xgb_risk_score.toFixed(1)}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Messages Area */}
      <div ref={listRef} className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden p-6 space-y-5 custom-scrollbar">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-center px-4">
            <div className="relative mb-6">
              <div className="w-20 h-20 rounded-2xl bg-gradient-to-br from-[#3BC7F5]/20 to-[#4FFFA7]/20 flex items-center justify-center border border-[#3BC7F5]/30">
                <Bot className="w-10 h-10 text-[#3BC7F5]" />
              </div>
              <div className="absolute -top-1 -right-1 w-6 h-6 rounded-full bg-[#4FFFA7] flex items-center justify-center">
                <span className="text-xs font-bold text-[#0B1E39]">AI</span>
              </div>
            </div>
            <h4 className="text-lg font-semibold text-[#D8E2F0] mb-2">
              {selectedParcelInfo 
                ? `Ready to answer questions about parcel ${selectedApn}`
                : 'Zoning Information Assistant'}
            </h4>
            <p className="text-sm text-[#D8E2F0]/60 max-w-md">
              {selectedParcelInfo 
                ? 'I have access to the selected parcel details. Ask me about zoning regulations, allowed uses, restrictions, or any other zoning-related questions.'
                : 'Select a parcel on the Map tab to get instant zoning information, or ask general zoning questions.'}
            </p>
            {selectedParcelInfo && (
              <div className="mt-4 px-4 py-2 rounded-lg bg-[#4FFFA7]/10 border border-[#4FFFA7]/30">
                <p className="text-xs text-[#4FFFA7] font-medium">
                  💡 Zoning information will be automatically fetched when you select a parcel
                </p>
              </div>
            )}
          </div>
        )}
        {messages.map((m) => {
          if (m.role === 'system') {
            return (
              <div key={m.id} className="flex justify-center">
                <div className="px-4 py-2 rounded-lg bg-[#3BC7F5]/10 border border-[#3BC7F5]/30">
                  <div className="flex items-center gap-2">
                    <Loader2 className="w-4 h-4 text-[#3BC7F5] animate-spin" />
                    <span className="text-xs text-[#3BC7F5] font-medium">{m.content}</span>
                  </div>
                </div>
              </div>
            );
          }
          
          return (
            <div
              key={m.id}
              className={`flex gap-4 ${
                m.role === 'user' ? 'justify-end' : 'justify-start'
              }`}
            >
              {m.role === 'assistant' && (
                <div className="flex-shrink-0 w-10 h-10 rounded-xl bg-gradient-to-br from-[#3BC7F5]/20 to-[#3BC7F5]/10 flex items-center justify-center border border-[#3BC7F5]/30 shadow-lg">
                  <Bot className="w-5 h-5 text-[#3BC7F5]" />
                </div>
              )}
              <div
                className={`max-w-[75%] rounded-2xl px-5 py-4 shadow-lg ${
                  m.role === 'user'
                    ? 'bg-gradient-to-br from-[#4FFFA7]/15 to-[#4FFFA7]/5 border border-[#4FFFA7]/40 text-[#D8E2F0] rounded-br-md'
                    : 'bg-gradient-to-br from-[#0F1F3D] to-[#0A1630] border border-[#1a2f4d] text-[#D8E2F0]/95 rounded-bl-md'
                }`}
              >
                {m.role === 'assistant' ? (
                  <div className="text-sm leading-relaxed max-w-none">
                    <ReactMarkdown
                      remarkPlugins={[remarkGfm]}
                      components={{
                        // Headings
                        h1: ({node, ...props}) => <h1 className="text-lg font-bold text-[#D8E2F0] mt-4 mb-2 first:mt-0" {...props} />,
                        h2: ({node, ...props}) => <h2 className="text-base font-bold text-[#D8E2F0] mt-3 mb-2 first:mt-0" {...props} />,
                        h3: ({node, ...props}) => <h3 className="text-sm font-bold text-[#D8E2F0] mt-3 mb-1 first:mt-0" {...props} />,
                        // Paragraphs
                        p: ({node, ...props}) => <p className="text-sm text-[#D8E2F0]/90 mb-2 last:mb-0 leading-relaxed" {...props} />,
                        // Lists
                        ul: ({node, ...props}) => <ul className="list-disc list-inside mb-2 space-y-1 text-[#D8E2F0]/90" {...props} />,
                        ol: ({node, ...props}) => <ol className="list-decimal list-inside mb-2 space-y-1 text-[#D8E2F0]/90" {...props} />,
                        li: ({node, ...props}) => <li className="text-sm text-[#D8E2F0]/90 ml-2" {...props} />,
                        // Code blocks
                        code: ({node, inline, className, ...props}: any) => {
                          const match = /language-(\w+)/.exec(className || '');
                          return inline ? (
                            <code className="px-1.5 py-0.5 rounded bg-[#1a2f4d] text-[#4FFFA7] text-xs font-mono border border-[#1a2f4d]" {...props} />
                          ) : (
                            <code className={className} {...props} />
                          );
                        },
                        pre: ({node, ...props}: any) => (
                          <pre className="p-3 rounded-lg bg-[#0A1630] border border-[#1a2f4d] overflow-x-auto mb-2" {...props} />
                        ),
                        // Links
                        a: ({node, ...props}) => <a className="text-[#3BC7F5] hover:text-[#4FFFA7] underline transition-colors" target="_blank" rel="noopener noreferrer" {...props} />,
                        // Blockquotes
                        blockquote: ({node, ...props}) => <blockquote className="border-l-4 border-[#3BC7F5]/50 pl-4 italic text-[#D8E2F0]/70 my-2" {...props} />,
                        // Tables
                        table: ({node, ...props}) => <table className="w-full border-collapse border border-[#1a2f4d] my-2" {...props} />,
                        thead: ({node, ...props}) => <thead className="bg-[#1a2f4d]/50" {...props} />,
                        tbody: ({node, ...props}) => <tbody {...props} />,
                        tr: ({node, ...props}) => <tr className="border-b border-[#1a2f4d]" {...props} />,
                        th: ({node, ...props}) => <th className="px-3 py-2 text-left text-xs font-semibold text-[#4FFFA7] border border-[#1a2f4d]" {...props} />,
                        td: ({node, ...props}) => <td className="px-3 py-2 text-sm text-[#D8E2F0]/90 border border-[#1a2f4d]" {...props} />,
                        // Horizontal rule
                        hr: ({node, ...props}) => <hr className="border-t border-[#1a2f4d] my-3" {...props} />,
                        // Strong and emphasis
                        strong: ({node, ...props}) => <strong className="font-bold text-[#D8E2F0]" {...props} />,
                        em: ({node, ...props}) => <em className="italic text-[#D8E2F0]/90" {...props} />,
                      }}
                    >
                      {m.content}
                    </ReactMarkdown>
                  </div>
                ) : (
                  <div className="text-sm leading-relaxed whitespace-pre-wrap">
                    {m.content}
                  </div>
                )}
                <div className="flex items-center gap-2 mt-3 pt-2 border-t border-[#1a2f4d]/50">
                  <div className="text-[10px] text-[#D8E2F0]/40">
                    {new Date(m.ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                  </div>
                </div>
              </div>
              {m.role === 'user' && (
                <div className="flex-shrink-0 w-10 h-10 rounded-xl bg-gradient-to-br from-[#4FFFA7]/20 to-[#4FFFA7]/10 flex items-center justify-center border border-[#4FFFA7]/30 shadow-lg">
                  <User className="w-5 h-5 text-[#4FFFA7]" />
                </div>
              )}
            </div>
          );
        })}
        {loading && (
          <div className="flex gap-3 justify-start">
            <div className="flex-shrink-0 w-8 h-8 rounded-full bg-[#3BC7F5]/20 flex items-center justify-center">
              <Bot className="w-4 h-4 text-[#3BC7F5]" />
            </div>
            <div className="bg-[#0F1F3D] border border-[#1a2f4d] rounded-2xl rounded-bl-sm px-4 py-3">
              <div className="flex items-center gap-2">
                <Loader2 className="w-4 h-4 text-[#3BC7F5] animate-spin" />
                <span className="text-sm text-[#D8E2F0]/60">Thinking...</span>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Input Area */}
      <div className="flex-shrink-0 p-5 border-t border-[#1a2f4d] bg-gradient-to-r from-[#0F1F3D] to-[#0A1630] backdrop-blur-sm">
        <div className="flex items-end gap-3">
          <div className="flex-1 relative">
            <div className="relative">
              <textarea
                className="w-full min-h-[52px] max-h-36 rounded-2xl bg-[#0B1E39] border-2 border-[#1a2f4d] px-5 py-4 text-sm text-[#D8E2F0] placeholder-[#D8E2F0]/40 outline-none resize-none focus:border-[#4FFFA7] focus:ring-2 focus:ring-[#4FFFA7]/20 transition-all shadow-lg"
                placeholder={selectedApn ? `Ask about parcel ${selectedApn}...` : 'Ask a zoning question...'}
                value={input}
                onChange={(e) => {
                  setInput(e.target.value);
                  const target = e.target;
                  target.style.height = 'auto';
                  target.style.height = `${Math.min(target.scrollHeight, 144)}px`;
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    void send();
                  }
                }}
                disabled={loading}
                rows={1}
              />
              {input.trim() && (
                <div className="absolute bottom-2 right-2 text-[10px] text-[#D8E2F0]/30">
                  Press Enter to send, Shift+Enter for new line
                </div>
              )}
            </div>
          </div>
          <button
            className={`h-[52px] w-[52px] rounded-2xl flex items-center justify-center transition-all transform ${
              loading || !input.trim()
                ? 'opacity-50 cursor-not-allowed bg-[#1a2f4d] border-2 border-[#1a2f4d]'
                : 'bg-gradient-to-br from-[#4FFFA7] to-[#3BC7F5] hover:from-[#4FFFA7]/90 hover:to-[#3BC7F5]/90 border-2 border-[#4FFFA7] hover:border-[#3BC7F5] shadow-xl shadow-[#4FFFA7]/30 hover:scale-105 active:scale-95'
            }`}
            onClick={() => void send()}
            disabled={loading || !input.trim()}
          >
            {loading ? (
              <Loader2 className="w-6 h-6 text-[#0B1E39] animate-spin" />
            ) : (
              <Send className="w-6 h-6 text-[#0B1E39]" />
            )}
          </button>
        </div>
        {selectedParcelInfo && (
          <div className="mt-3 flex items-center gap-2 px-3 py-2 rounded-lg bg-[#4FFFA7]/10 border border-[#4FFFA7]/30">
            <span className="w-2 h-2 rounded-full bg-[#4FFFA7] animate-pulse"></span>
            <p className="text-xs text-[#4FFFA7] font-medium">
              Parcel context will be included with your question
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
