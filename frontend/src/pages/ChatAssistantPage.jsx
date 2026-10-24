import React, { useState, useRef, useEffect } from 'react';
import { motion } from 'framer-motion';
import {
  Sparkles, Send, Bot, RefreshCw, Copy, Check, ExternalLink, Search, Info,
  BookOpen, ShieldCheck, Database, Cpu, Layers
} from 'lucide-react';
import PageLayout from '../components/PageLayout';
import Card, { CardHeader } from '../components/common/Card';
import Button from '../components/common/Button';
import Badge from '../components/common/Badge';
import { sendChatMessage } from '../api/client';
import { useToast } from '../context/ToastContext';

const PROMPT_TEMPLATES = [
  {
    title: 'Model Confidence Interpretation',
    desc: 'What does a neural confidence score mean versus clinical diagnosis?',
    query: 'Explain the difference between a 1D-CNN softmax confidence score and a clinical disease diagnosis.',
  },
  {
    title: 'BRCA1/BRCA2 SNV Analysis',
    desc: 'Search Google & ClinVar for pathogenic single nucleotide variants.',
    query: 'Search Google for ClinVar pathogenic single nucleotide variants associated with BRCA1 and BRCA2.',
  },
  {
    title: 'SHAP Attribution Interpretation',
    desc: 'How to interpret SHAP feature attributions across 201-bp windows?',
    query: 'How should a lab technician interpret SHAP positive and negative feature attributions in a 201-bp window?',
  },
  {
    title: '1D-CNN Tokenizer Breakdown',
    desc: 'Explain one-hot integer tokenization mapping (A=0, T=1, G=2, C=3, N=4).',
    query: 'Explain how the GenomeAI tokenizer converts raw nucleotide sequences into integer tokens for 1D-CNN tensor inference.',
  },
];

export default function ChatAssistantPage() {
  const { showSuccess, showError } = useToast();
  const [inputMessage, setInputMessage] = useState('');
  const [forceSearch, setForceSearch] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [copiedIndex, setCopiedIndex] = useState(null);

  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content:
        '### Welcome to GenomeAI Intelligence Workbench\n\nI am your **AI Chat Assistant**, powered by **Google Gemini 2.5** with native **Google Search Grounding**. You can query sequence classifications, SHAP attributions, ClinVar variants, or LIS system capabilities.',
      sources: [],
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    },
  ]);

  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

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
        'Failed to process AI query.';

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
    showSuccess('Copied to clipboard');
    setTimeout(() => setCopiedIndex(null), 2000);
  };

  const renderFormattedContent = (content) => {
    const lines = content.split('\n');
    return lines.map((line, idx) => {
      if (line.startsWith('### ')) {
        return <h4 key={idx} className="text-sm font-bold text-[#0f766e] mt-3 mb-1">{line.replace('### ', '')}</h4>;
      }
      if (line.startsWith('**') && line.endsWith('**')) {
        return <p key={idx} className="font-bold text-stone-900 my-1">{line.replace(/\*\*/g, '')}</p>;
      }
      if (line.startsWith('- ')) {
        return (
          <li key={idx} className="ml-4 list-disc text-stone-700 text-xs my-0.5">
            {line.replace('- ', '')}
          </li>
        );
      }
      return (
        <p key={idx} className="text-xs text-stone-700 leading-relaxed my-1">
          {line}
        </p>
      );
    });
  };

  return (
    <PageLayout
      title="AI Research Assistant Workspace"
      subtitle="Interact with Google Gemini LLM, native Google Search Grounding, and verified GenomeAI context"
    >
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6 max-w-7xl mx-auto">
        {/* Main Conversation Window */}
        <div className="lg:col-span-3 space-y-4">
          <div className="glass-panel-elevated h-[640px] flex flex-col p-0 overflow-hidden shadow-sm">
            {/* Header */}
            <div className="p-4 border-b border-slate-200/70 bg-white/50 backdrop-blur-md flex items-center justify-between shrink-0">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-teal-50 border border-teal-200/80 flex items-center justify-center text-[#0f766e] shadow-xs">
                  <Sparkles className="w-4 h-4 text-[#0f766e]" />
                </div>
                <div>
                  <h2 className="text-sm font-bold text-stone-900 tracking-tight">Genomic Intelligence Workspace</h2>
                  <p className="text-[11px] text-slate-500">Project-aware conversational assistant with native Google Search Grounding</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="px-2.5 py-1 rounded-full text-[10px] font-semibold bg-cyan-50/80 text-[#0891b2] border border-cyan-200/70 flex items-center gap-1 shadow-2xs">
                  <Cpu className="w-3 h-3 text-[#0891b2]" /> Gemini 2.5
                </span>
                <span className="px-2.5 py-1 rounded-full text-[10px] font-semibold bg-emerald-50/80 text-emerald-700 border border-emerald-200/70 flex items-center gap-1 shadow-2xs">
                  <Search className="w-3 h-3 text-emerald-600" /> Google Grounded
                </span>
              </div>
            </div>

            {/* Conversation Messages */}
            <div className="flex-1 p-5 overflow-y-auto space-y-4 text-xs">
              {messages.map((msg, idx) => (
                <div key={idx} className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
                  <div className="flex items-center gap-2 mb-1 text-[10px] text-slate-500 font-medium">
                    <span>{msg.role === 'user' ? 'You' : 'GenomeAI Assistant'}</span>
                    <span>•</span>
                    <span>{msg.timestamp}</span>
                  </div>

                  <div
                    className={`relative group max-w-[85%] p-4 rounded-2xl border transition-all ${
                      msg.role === 'user'
                        ? 'bg-gradient-to-r from-[#0f766e] to-[#0d9488] text-white border-transparent shadow-xs rounded-tr-none'
                        : msg.isError
                        ? 'bg-rose-50 border-rose-200 text-rose-800 rounded-tl-none shadow-xs'
                        : 'glass-panel-subtle border-slate-200/80 text-stone-800 rounded-tl-none shadow-xs'
                    }`}
                  >
                    {renderFormattedContent(msg.content)}

                    {/* Grounding sources section */}
                    {msg.sources && msg.sources.length > 0 && (
                      <div className="mt-4 pt-3 border-t border-slate-200/70 space-y-1.5">
                        <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider flex items-center gap-1">
                          <Search className="w-3 h-3 text-[#0891b2]" /> Google Search Grounding Sources
                        </span>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          {msg.sources.map((src, sIdx) => (
                            <a
                              key={sIdx}
                              href={src.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="p-2 rounded-xl bg-white/80 hover:bg-white text-[11px] text-[#0f766e] border border-slate-200/80 transition-all flex items-center justify-between shadow-2xs"
                            >
                              <span className="truncate">{src.title}</span>
                              <ExternalLink className="w-3 h-3 shrink-0 ml-1.5 opacity-70" />
                            </a>
                          ))}
                        </div>
                      </div>
                    )}

                    <div className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity flex items-center gap-1 bg-white/90 p-1 rounded-lg border border-slate-200 shadow-xs">
                      <button
                        onClick={() => handleCopy(msg.content, idx)}
                        className="p-1 text-slate-500 hover:text-[#0f766e] transition-colors cursor-pointer"
                        title="Copy text"
                      >
                        {copiedIndex === idx ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
                      </button>
                    </div>
                  </div>
                </div>
              ))}

              {isLoading && (
                <div className="flex items-center gap-2 text-slate-500 text-xs p-3">
                  <div className="w-4 h-4 rounded-full border-2 border-[#0f766e] border-t-transparent animate-spin" />
                  <span>Synthesizing response with Google Search Grounding...</span>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* Input Form */}
            <div className="p-4 bg-white/60 border-t border-slate-200/70 space-y-3 backdrop-blur-md">
              <div className="flex items-center justify-between text-xs text-slate-500">
                <label className="flex items-center gap-2 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={forceSearch}
                    onChange={(e) => setForceSearch(e.target.checked)}
                    className="rounded bg-white border-slate-300 text-[#0f766e] focus:ring-teal-500"
                  />
                  <span>Force Google Search Grounding</span>
                </label>
                <span>Max 4000 characters</span>
              </div>

              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={inputMessage}
                  onChange={(e) => setInputMessage(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleSend()}
                  placeholder="Ask a question about genomic predictions, variant significance, or model architecture..."
                  disabled={isLoading}
                  className="flex-1 p-3 rounded-xl glass-input text-stone-900 text-xs focus:outline-none"
                />

                <button
                  onClick={() => handleSend()}
                  disabled={isLoading || !inputMessage.trim()}
                  className="bg-gradient-to-r from-[#0f766e] to-[#0d9488] hover:brightness-105 text-white text-xs font-semibold px-4 py-3 rounded-xl flex items-center gap-2 shadow-xs transition-all disabled:opacity-40 cursor-pointer"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>Send</span>
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Right Sidebar: Suggested Prompts & System Status */}
        <div className="space-y-6">
          <div className="glass-panel p-5 space-y-3">
            <div className="flex items-center gap-2 border-b border-slate-200/60 pb-2">
              <BookOpen className="w-4 h-4 text-[#0f766e]" />
              <h3 className="text-xs font-bold text-stone-900">Suggested Scientific Queries</h3>
            </div>
            <div className="space-y-2.5 text-xs">
              {PROMPT_TEMPLATES.map((item, idx) => (
                <div
                  key={idx}
                  onClick={() => handleSend(item.query)}
                  className="p-3 rounded-xl glass-panel-subtle hover:bg-white border border-slate-200/70 hover:border-teal-400/60 cursor-pointer transition-all shadow-2xs"
                >
                  <p className="font-bold text-stone-900">{item.title}</p>
                  <p className="text-[11px] text-slate-500 mt-1 leading-snug">{item.desc}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="glass-panel p-5 space-y-3">
            <div className="flex items-center gap-2 border-b border-slate-200/60 pb-2">
              <ShieldCheck className="w-4 h-4 text-[#0f766e]" />
              <h3 className="text-xs font-bold text-stone-900">System Capabilities</h3>
            </div>
            <div className="space-y-2 text-xs text-stone-700">
              <div className="flex items-center justify-between p-2.5 rounded-lg bg-white/70 border border-slate-200/60 shadow-2xs">
                <span className="text-slate-500">LLM Engine</span>
                <span className="font-mono text-[#0f766e] font-bold">Gemini 2.5 Flash</span>
              </div>
              <div className="flex items-center justify-between p-2.5 rounded-lg bg-white/70 border border-slate-200/60 shadow-2xs">
                <span className="text-slate-500">Grounding Engine</span>
                <span className="font-mono text-[#0891b2] font-bold">google_search</span>
              </div>
              <div className="flex items-center justify-between p-2.5 rounded-lg bg-white/70 border border-slate-200/60 shadow-2xs">
                <span className="text-slate-500">Verification Scope</span>
                <span className="font-mono text-amber-700 font-bold">NCBI &amp; ClinVar</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </PageLayout>
  );
}
