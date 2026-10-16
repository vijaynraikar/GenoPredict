import React, { useState, useRef, useEffect } from 'react';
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
      const formattedHistory = newHistory.map((m) => ({
        role: m.role,
        content: m.content,
      }));

      const response = await sendChatMessage(queryText, {
        conversationHistory: formattedHistory,
        analysisId: contextAnalysisId,
        sampleId: contextSampleId,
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
          className="fixed bottom-6 right-6 z-40 p-3.5 rounded-2xl bg-gradient-to-r from-emerald-500 to-teal-500 text-slate-950 font-bold shadow-[0_0_25px_rgba(16,185,129,0.4)] hover:shadow-[0_0_35px_rgba(16,185,129,0.6)] hover:scale-105 transition-all duration-200 flex items-center gap-2.5 cursor-pointer border border-emerald-400/40"
        >
          <div className="relative">
            <Bot className="w-6 h-6 text-slate-950" />
            <span className="absolute -top-1 -right-1 w-2.5 h-2.5 rounded-full bg-cyan-400 animate-ping" />
          </div>
          <span className="text-xs font-black uppercase tracking-wider text-slate-950">AI Assistant</span>
        </motion.button>
      )}

      {/* Floating Chat Drawer Window */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, y: 20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 20, scale: 0.95 }}
            transition={{ duration: 0.2 }}
            className="fixed bottom-6 right-6 z-50 w-[420px] max-w-[calc(100vw-32px)] h-[580px] max-h-[calc(100vh-48px)] rounded-3xl bg-[#030712]/95 border border-slate-800 shadow-[0_0_40px_rgba(0,0,0,0.8)] flex flex-col overflow-hidden backdrop-blur-xl"
          >
            {/* Drawer Header */}
            <div className="flex items-center justify-between p-4 bg-slate-900/90 border-b border-slate-800/80">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-xl bg-emerald-500/20 border border-emerald-500/40 text-emerald-400">
                  <Sparkles className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-xs font-bold text-slate-100 flex items-center gap-1.5">
                    GenomeAI Assistant
                    <span className="px-1.5 py-0.5 rounded-md bg-emerald-500/20 text-emerald-400 text-[10px] font-mono border border-emerald-500/30">
                      Gemini 2.5
                    </span>
                  </h3>
                  <p className="text-[10px] text-slate-400">Project-Aware & Google Search Grounded</p>
                </div>
              </div>

              <button
                onClick={() => setIsOpen(false)}
                className="p-1.5 rounded-xl bg-slate-800/80 text-slate-400 hover:text-white hover:bg-slate-700 transition-colors"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Context Badge if bound to sample */}
            {(contextSampleId || contextAnalysisId) && (
              <div className="px-4 py-2 bg-emerald-950/40 border-b border-emerald-500/20 flex items-center justify-between text-[11px] text-emerald-300">
                <span className="flex items-center gap-1 font-mono">
                  <Info className="w-3.5 h-3.5" /> Bound Context: {contextSampleId || contextAnalysisId}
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
                  <div className="flex items-center gap-1.5 mb-1 px-1 text-[10px] text-slate-500">
                    <span>{msg.role === 'user' ? 'You' : 'GenomeAI Assistant'}</span>
                    <span>•</span>
                    <span>{msg.timestamp}</span>
                  </div>

                  <div
                    className={`relative group max-w-[88%] p-3.5 rounded-2xl border transition-all ${
                      msg.role === 'user'
                        ? 'bg-emerald-600/20 border-emerald-500/40 text-slate-100 rounded-tr-none'
                        : msg.isError
                        ? 'bg-rose-950/40 border-rose-500/40 text-rose-200 rounded-tl-none'
                        : 'bg-slate-900/90 border-slate-800 text-slate-200 rounded-tl-none'
                    }`}
                  >
                    {renderFormattedContent(msg.content)}

                    {/* Sources section if present */}
                    {msg.sources && msg.sources.length > 0 && (
                      <div className="mt-3 pt-2.5 border-t border-slate-800/80 space-y-1">
                        <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1">
                          <Search className="w-3 h-3 text-cyan-400" /> Google Search Grounding Sources
                        </span>
                        {msg.sources.map((src, sIdx) => (
                          <a
                            key={sIdx}
                            href={src.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="block p-1.5 rounded-lg bg-slate-950/60 hover:bg-slate-800 text-[11px] text-cyan-300 border border-slate-800 transition-colors truncate flex items-center justify-between"
                          >
                            <span className="truncate">{src.title}</span>
                            <ExternalLink className="w-3 h-3 shrink-0 ml-1 opacity-70" />
                          </a>
                        ))}
                      </div>
                    )}

                    {/* Message Actions */}
                    <div className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity flex items-center gap-1 bg-slate-950/80 p-1 rounded-lg border border-slate-800">
                      <button
                        onClick={() => handleCopy(msg.content, idx)}
                        className="p-1 text-slate-400 hover:text-emerald-400 transition-colors"
                        title="Copy message text"
                      >
                        {copiedIndex === idx ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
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
                <div className="flex items-center gap-2 text-slate-400 text-xs p-2">
                  <div className="w-4 h-4 rounded-full border-2 border-emerald-400 border-t-transparent animate-spin" />
                  <span>Synthesizing response & Google Search Grounding...</span>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* Suggested Chips */}
            {messages.length < 3 && !isLoading && (
              <div className="px-4 py-2 border-t border-slate-800/60 flex items-center gap-1.5 overflow-x-auto text-[11px] scrollbar-none">
                {SUGGESTED_QUESTIONS.map((q, idx) => (
                  <button
                    key={idx}
                    onClick={() => handleSend(q)}
                    className="whitespace-nowrap px-2.5 py-1 rounded-lg bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-800 hover:border-emerald-500/40 transition-colors cursor-pointer shrink-0"
                  >
                    {q}
                  </button>
                ))}
              </div>
            )}

            {/* Input Bar */}
            <div className="p-3 bg-slate-900/90 border-t border-slate-800 space-y-2">
              <div className="flex items-center justify-between text-[11px] px-1 text-slate-400">
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={forceSearch}
                    onChange={(e) => setForceSearch(e.target.checked)}
                    className="rounded bg-slate-950 border-slate-700 text-emerald-500 focus:ring-emerald-500/20"
                  />
                  <span className="flex items-center gap-1">
                    <Search className="w-3 h-3 text-cyan-400" /> Force Google Search Grounding
                  </span>
                </label>
                <span>Max 4000 chars</span>
              </div>

              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={inputMessage}
                  onChange={(e) => setInputMessage(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleSend()}
                  placeholder="Ask about DNA predictions, SHAP, ClinVar, or literature..."
                  disabled={isLoading}
                  className="flex-1 p-2.5 rounded-xl bg-slate-950 border border-slate-800 text-slate-100 text-xs focus:outline-none focus:border-emerald-500/50 transition-colors"
                />

                <button
                  onClick={() => handleSend()}
                  disabled={isLoading || !inputMessage.trim()}
                  className="p-2.5 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-500 text-slate-950 font-bold disabled:opacity-50 hover:scale-105 transition-all cursor-pointer"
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
