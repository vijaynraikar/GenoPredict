import React, { useState, useRef, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Bot, MessageSquare, X, Send, Sparkles, RefreshCw, Copy, Check, ExternalLink,
  Search, Info, User, ChevronDown, ShieldAlert
} from 'lucide-react';
import { sendChatMessage } from '../../api/client';
import { useToast } from '../../context/ToastContext';

const SUGGESTED_QUESTIONS = [
  'What does a neural confidence score mean in GenomeAI?',
  'Explain BRCA2 variant predictions and SHAP attributions.',
  'Search Google for ClinVar pathogenic Breast Cancer SNVs.',
  'How does the 1D-CNN tokenizer map DNA bases?',
];

export default function ChatWidget({ contextAnalysisId = null, contextSampleId = null }) {
  const location = useLocation();
  const routeResult = location.state?.result;
  const activeAnalysisId = contextAnalysisId || routeResult?.analysis_id || location.state?.analysisId || null;
  const activeSampleId = contextSampleId || location.state?.sampleId || routeResult?.sample_id || null;
  const { showSuccess, showError } = useToast();
  const [isOpen, setIsOpen] = useState(false);
  const [inputMessage, setInputMessage] = useState('');
  const [forceSearch, setForceSearch] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [copiedIndex, setCopiedIndex] = useState(null);

  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content:
        'Hello! I am **GenomeAI Assistant**. Ask me about DNA sequence predictions, SHAP feature attributions, ClinVar genomic evidence, or model metrics.',
      sources: [],
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    },
  ]);

  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    if (isOpen) {
      scrollToBottom();
    }
  }, [messages, isOpen]);

  const handleSend = async (textToSend = null) => {
    const queryText = textToSend || inputMessage;
    if (!queryText.trim() || isLoading) return;

    const userTurn = {
      role: 'user',
      content: queryText.trim(),
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    const newHistory = [...messages, userTurn];
    setMessages(newHistory);
    if (!textToSend) setInputMessage('');
    setIsLoading(true);

    try {
      const formattedHistory = messages.slice(-10).map((m) => ({
        role: m.role,
        content: m.content,
      }));

      const response = await sendChatMessage(queryText, {
        conversationHistory: formattedHistory,
        analysisId: activeAnalysisId,
        sampleId: activeSampleId,
        forceSearch,
      });

      if (response && response.success) {
        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: response.reply,
            sources: response.sources || [],
            searchQueries: response.search_queries || [],
            searchUsed: response.search_used || response.grounding_used,
            mode: response.mode,
            providerModel: response.provider_model,
            apiError: response.api_error,
            timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          },
        ]);
      } else {
        throw new Error(response?.detail?.message || response?.error || 'Chat query failed.');
      }
    } catch (err) {
      const errorMsg =
        err.response?.data?.detail?.message ||
        (typeof err.response?.data?.detail === 'string' ? err.response.data.detail : null) ||
        err.message ||
        'Failed to connect to AI Assistant.';

      showError(errorMsg);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: `⚠️ **Error**: ${errorMsg}`,
          isError: true,
          failedMessage: queryText,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleCopy = (text, idx) => {
    navigator.clipboard.writeText(text);
    setCopiedIndex(idx);
    showSuccess('Message copied to clipboard');
    setTimeout(() => setCopiedIndex(null), 2000);
  };

  const handleRetry = (failedText) => {
    handleSend(failedText);
  };

  const renderFormattedContent = (content) => {
    const lines = content.split('\n');
    return lines.map((line, idx) => {
      if (line.startsWith('### ')) {
        return <h4 key={idx} className="text-sm font-bold text-emerald-400 mt-2 mb-1">{line.replace('### ', '')}</h4>;
      }
      if (line.startsWith('**') && line.endsWith('**')) {
        return <p key={idx} className="font-bold text-slate-100 my-1">{line.replace(/\*\*/g, '')}</p>;
      }
      if (line.startsWith('- ')) {
        return (
          <li key={idx} className="ml-4 list-disc text-slate-300 text-xs my-0.5">
            {line.replace('- ', '')}
          </li>
        );
      }
      return (
        <p key={idx} className="text-xs text-slate-200 leading-relaxed my-1">
          {line}
        </p>
      );
    });
  };

  return (
    <>
      {/* Floating Toggle Button */}
      {!isOpen && (
        <motion.button
          initial={{ scale: 0.8, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          onClick={() => setIsOpen(true)}
          className="fixed bottom-5 right-5 sm:bottom-6 sm:right-6 lg:bottom-7 lg:right-7 z-40 p-3 sm:p-3.5 rounded-2xl bg-gradient-to-r from-[#19E6E6] via-[#0E9F9A] to-[#0891b2] text-[#04151D] font-extrabold shadow-[0_0_30px_rgba(25,230,230,0.45)] hover:shadow-[0_0_40px_rgba(25,230,230,0.65)] hover:scale-105 transition-all duration-200 flex items-center gap-2.5 cursor-pointer border border-[#19E6E6]/60"
        >
          <div className="relative">
            <Bot className="w-5 h-5 sm:w-6 sm:h-6 text-[#04151D]" />
            <span className="absolute -top-1 -right-1 w-2.5 h-2.5 rounded-full bg-[#E7F4F4] animate-ping" />
          </div>
          <span className="text-xs font-black uppercase tracking-wider text-[#04151D]">AI Assistant</span>
        </motion.button>
      )}

      {/* Floating Chat Drawer Window */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, y: 20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 20, scale: 0.95 }}
            transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
            className="fixed bottom-5 right-5 sm:bottom-6 sm:right-6 lg:bottom-7 lg:right-7 z-50 w-[430px] max-w-[calc(100vw-40px)] h-[580px] max-h-[calc(100vh-60px)] rounded-3xl bg-[#092629]/95 border border-[rgba(147,231,231,0.28)] shadow-[0_16px_50px_rgba(0,0,0,0.85),0_0_30px_rgba(25,230,230,0.12)] flex flex-col overflow-hidden backdrop-blur-2xl"
          >
            {/* Drawer Header */}
            <div className="flex items-center justify-between p-4 bg-[rgba(16,54,56,0.92)] border-b border-[rgba(147,231,231,0.2)]">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-xl bg-[rgba(25,230,230,0.15)] border border-[#19E6E6]/40 text-[#19E6E6]">
                  <Sparkles className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-xs font-bold text-[#E7F4F4] flex items-center gap-1.5">
                    GenomeAI Assistant
                    <span className="px-1.5 py-0.5 rounded-md bg-[rgba(25,230,230,0.15)] text-[#19E6E6] text-[10px] font-mono border border-[#19E6E6]/30">
                      Gemini API
                    </span>
                  </h3>
                  <p className="text-[10px] text-[#A9C2C4]">Project-Aware & Google Search Grounded</p>
                </div>
              </div>

              <button
                onClick={() => setIsOpen(false)}
                className="p-1.5 rounded-xl bg-[rgba(22,65,67,0.7)] text-[#A9C2C4] hover:text-[#19E6E6] hover:bg-[rgba(25,230,230,0.15)] transition-colors cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Context Badge if bound to sample */}
            {(activeSampleId || activeAnalysisId) && (
              <div className="px-4 py-2 bg-[rgba(14,159,154,0.15)] border-b border-[#19E6E6]/20 flex items-center justify-between text-[11px] text-[#A5F3F3]">
                <span className="flex items-center gap-1 font-mono">
                  <Info className="w-3.5 h-3.5 text-[#19E6E6]" /> Bound Context: {activeSampleId || activeAnalysisId}
                </span>
              </div>
            )}

            {/* Chat Messages Body */}
            <div className="flex-1 p-4 overflow-y-auto space-y-3.5 text-xs">
              {messages.map((msg, idx) => (
                <div
                  key={idx}
                  className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
                >
                  <div className="flex items-center gap-1.5 mb-1 px-1 text-[10px] text-[#6B8B8E]">
                    <span>{msg.role === 'user' ? 'You' : 'GenomeAI Assistant'}</span>
                    <span>•</span>
                    <span>{msg.timestamp}</span>
                    {msg.mode === 'local_fallback' && (
                      <span className="rounded-full border border-amber-400/30 bg-amber-950/40 px-1.5 py-0.5 text-[9px] font-semibold text-amber-200">
                        Gemini unavailable · Local knowledge
                      </span>
                    )}
                    {msg.providerModel && (
                      <span className="rounded-full border border-[rgba(147,231,231,0.18)] px-1.5 py-0.5 text-[9px] text-[#A9C2C4]">
                        {msg.providerModel}
                      </span>
                    )}
                  </div>

                  <div
                    className={`relative group max-w-[88%] p-3.5 rounded-2xl border transition-all ${
                      msg.role === 'user'
                        ? 'bg-[rgba(25,230,230,0.18)] border-[#19E6E6]/40 text-[#E7F4F4] rounded-tr-none'
                        : msg.isError
                        ? 'bg-rose-950/40 border-rose-500/40 text-rose-200 rounded-tl-none'
                        : 'bg-[rgba(16,54,56,0.78)] border-[rgba(147,231,231,0.20)] text-[#E7F4F4] rounded-tl-none'
                    }`}
                  >
                    {msg.apiError && (
                      <div role="status" className="mb-2 rounded-lg border border-amber-400/30 bg-amber-950/35 px-2.5 py-2 text-[10px] leading-relaxed text-amber-100">
                        <span className="font-bold">Gemini setup or request issue:</span> {msg.apiError}
                      </div>
                    )}
                    {renderFormattedContent(msg.content)}

                    {/* Sources section if present */}
                    {msg.sources && msg.sources.length > 0 && (
                      <div className="mt-3 pt-2.5 border-t border-[rgba(147,231,231,0.18)] space-y-1">
                        <span className="text-[10px] font-bold text-[#A9C2C4] uppercase tracking-wider flex items-center gap-1">
                          <Search className="w-3 h-3 text-[#19E6E6]" /> Google Search Grounding Sources
                        </span>
                        {msg.sources.map((src, sIdx) => (
                          <a
                            key={sIdx}
                            href={src.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="block p-1.5 rounded-lg bg-[#04151D]/80 hover:bg-[#04151D] text-[11px] text-[#A5F3F3] border border-[rgba(147,231,231,0.2)] transition-colors truncate flex items-center justify-between"
                          >
                            <span className="truncate">{src.title}</span>
                            <ExternalLink className="w-3 h-3 shrink-0 ml-1 opacity-70" />
                          </a>
                        ))}
                      </div>
                    )}

                    {/* Message Actions */}
                    <div className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity flex items-center gap-1 bg-[#04151D]/90 p-1 rounded-lg border border-[rgba(147,231,231,0.2)]">
                      <button
                        onClick={() => handleCopy(msg.content, idx)}
                        className="p-1 text-[#A9C2C4] hover:text-[#19E6E6] transition-colors"
                        title="Copy message text"
                      >
                        {copiedIndex === idx ? <Check className="w-3 h-3 text-[#19E6E6]" /> : <Copy className="w-3 h-3" />}
                      </button>

                      {msg.isError && msg.failedMessage && (
                        <button
                          onClick={() => handleRetry(msg.failedMessage)}
                          className="p-1 text-rose-400 hover:text-rose-200 transition-colors"
                          title="Retry message"
                        >
                          <RefreshCw className="w-3 h-3" />
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              ))}

              {isLoading && (
                <div className="flex items-center gap-2 text-[#A9C2C4] text-xs p-2">
                  <div className="w-4 h-4 rounded-full border-2 border-[#19E6E6] border-t-transparent animate-spin" />
                  <span>Synthesizing response & Google Search Grounding...</span>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* Suggested Chips */}
            {messages.length < 3 && !isLoading && (
              <div className="px-4 py-2 border-t border-[rgba(147,231,231,0.15)] flex items-center gap-1.5 overflow-x-auto text-[11px] scrollbar-none">
                {SUGGESTED_QUESTIONS.map((q, idx) => (
                  <button
                    key={idx}
                    onClick={() => handleSend(q)}
                    className="whitespace-nowrap px-2.5 py-1 rounded-lg bg-[rgba(22,65,67,0.6)] hover:bg-[rgba(22,65,67,0.9)] text-[#A5F3F3] border border-[rgba(147,231,231,0.2)] hover:border-[#19E6E6]/50 transition-colors cursor-pointer shrink-0"
                  >
                    {q}
                  </button>
                ))}
              </div>
            )}

            {/* Input Bar */}
            <div className="p-3 bg-[rgba(16,54,56,0.95)] border-t border-[rgba(147,231,231,0.2)] space-y-2">
              <div className="flex items-center justify-between text-[11px] px-1 text-[#A9C2C4]">
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={forceSearch}
                    onChange={(e) => setForceSearch(e.target.checked)}
                    className="rounded bg-[#04151D] border-[rgba(147,231,231,0.3)] text-[#19E6E6] focus:ring-[#19E6E6]/30"
                  />
                  <span className="flex items-center gap-1">
                    <Search className="w-3 h-3 text-[#19E6E6]" /> Force Google Search Grounding
                  </span>
                </label>
                <span className="text-[#6B8B8E]">Max 4000 chars</span>
              </div>

              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={inputMessage}
                  onChange={(e) => setInputMessage(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleSend()}
                  placeholder="Ask about DNA predictions, SHAP, ClinVar, or literature..."
                  disabled={isLoading}
                  className="flex-1 p-2.5 rounded-xl bg-[#04151D] border border-[rgba(147,231,231,0.24)] text-[#E7F4F4] text-xs focus:outline-none focus:border-[#19E6E6] focus:ring-1 focus:ring-[#19E6E6] transition-colors placeholder:text-[#6B8B8E]"
                />

                <button
                  onClick={() => handleSend()}
                  disabled={isLoading || !inputMessage.trim()}
                  className="p-2.5 rounded-xl bg-gradient-to-r from-[#19E6E6] via-[#0E9F9A] to-[#0891b2] text-[#04151D] font-bold disabled:opacity-50 hover:brightness-110 shadow-[0_0_15px_rgba(25,230,230,0.3)] transition-all cursor-pointer"
                >
                  <Send className="w-4 h-4" />
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
