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
      const formattedHistory = newHistory.map((m) => ({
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
        return <h4 key={idx} className="text-sm font-bold text-emerald-400 mt-3 mb-1">{line.replace('### ', '')}</h4>;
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
    <PageLayout
      title="AI Chat Assistant Workspace"
      subtitle="Interact with Google Gemini LLM, native Google Search Grounding, and verified GenomeAI context"
    >
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6 max-w-7xl mx-auto">
        {/* Main Conversation Window */}
        <div className="lg:col-span-3 space-y-4">
          <Card gradient glow className="h-[620px] flex flex-col p-0 overflow-hidden">
            <CardHeader
              title="Genomic Intelligence Workspace"
              subtitle="Project-aware conversational assistant with native Google Search Grounding"
              icon={Sparkles}
              action={
                <div className="flex items-center gap-2">
                  <Badge variant="cyan" icon={Cpu}>
                    Gemini 2.5
                  </Badge>
                  <Badge variant="success" icon={Search}>
                    Google Grounded
                  </Badge>
                </div>
              }
            />

            {/* Conversation Messages */}
            <div className="flex-1 p-5 overflow-y-auto space-y-4 text-xs">
              {messages.map((msg, idx) => (
                <div key={idx} className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
                  <div className="flex items-center gap-2 mb-1 text-[10px] text-slate-500">
                    <span>{msg.role === 'user' ? 'You' : 'GenomeAI Assistant'}</span>
                    <span>•</span>
                    <span>{msg.timestamp}</span>
                  </div>

                  <div
                    className={`relative group max-w-[85%] p-4 rounded-2xl border transition-all ${
                      msg.role === 'user'
                        ? 'bg-emerald-600/20 border-emerald-500/40 text-slate-100 rounded-tr-none'
                        : msg.isError
                        ? 'bg-rose-950/40 border-rose-500/40 text-rose-200 rounded-tl-none'
                        : 'bg-slate-900/90 border-slate-800 text-slate-200 rounded-tl-none'
                    }`}
                  >
                    {renderFormattedContent(msg.content)}

                    {/* Grounding sources section */}
                    {msg.sources && msg.sources.length > 0 && (
                      <div className="mt-4 pt-3 border-t border-slate-800 space-y-1.5">
                        <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1">
                          <Search className="w-3 h-3 text-cyan-400" /> Google Search Grounding Sources
                        </span>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          {msg.sources.map((src, sIdx) => (
                            <a
                              key={sIdx}
                              href={src.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="p-2 rounded-xl bg-slate-950/70 hover:bg-slate-800 text-[11px] text-cyan-300 border border-slate-800/80 transition-colors flex items-center justify-between"
                            >
                              <span className="truncate">{src.title}</span>
                              <ExternalLink className="w-3 h-3 shrink-0 ml-1.5 opacity-70" />
                            </a>
                          ))}
                        </div>
                      </div>
                    )}

                    <div className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity flex items-center gap-1 bg-slate-950/80 p-1 rounded-lg border border-slate-800">
                      <button
                        onClick={() => handleCopy(msg.content, idx)}
                        className="p-1 text-slate-400 hover:text-emerald-400 transition-colors"
                        title="Copy text"
                      >
                        {copiedIndex === idx ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                      </button>
                    </div>
                  </div>
                </div>
              ))}

              {isLoading && (
                <div className="flex items-center gap-2 text-slate-400 text-xs p-3">
                  <div className="w-4 h-4 rounded-full border-2 border-emerald-400 border-t-transparent animate-spin" />
                  <span>Synthesizing response with Google Search Grounding...</span>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* Input Form */}
            <div className="p-4 bg-slate-900/90 border-t border-slate-800 space-y-3">
              <div className="flex items-center justify-between text-xs text-slate-400">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={forceSearch}
                    onChange={(e) => setForceSearch(e.target.checked)}
                    className="rounded bg-slate-950 border-slate-700 text-emerald-500"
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
                  className="flex-1 p-3 rounded-xl bg-slate-950 border border-slate-800 text-slate-100 text-xs focus:outline-none focus:border-emerald-500/50"
                />

                <Button
                  variant="gradient"
                  onClick={() => handleSend()}
                  isDisabled={isLoading || !inputMessage.trim()}
                  icon={Send}
                >
                  Send
                </Button>
              </div>
            </div>
          </Card>
        </div>

        {/* Right Sidebar: Suggested Prompts & System Status */}
        <div className="space-y-6">
          <Card>
            <CardHeader title="Suggested Scientific Queries" icon={BookOpen} />
            <div className="space-y-2.5 text-xs">
              {PROMPT_TEMPLATES.map((item, idx) => (
                <div
                  key={idx}
                  onClick={() => handleSend(item.query)}
                  className="p-3 rounded-xl bg-slate-950/80 border border-slate-800 hover:border-emerald-500/40 hover:bg-slate-900 cursor-pointer transition-all"
                >
                  <p className="font-bold text-slate-200">{item.title}</p>
                  <p className="text-[11px] text-slate-400 mt-1">{item.desc}</p>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader title="System Capabilities" icon={ShieldCheck} />
            <div className="space-y-2 text-xs text-slate-300">
              <div className="flex items-center justify-between p-2 rounded-lg bg-slate-950 border border-slate-800">
                <span>LLM Engine</span>
                <span className="font-mono text-emerald-400 font-bold">Gemini 2.5 Flash</span>
              </div>
              <div className="flex items-center justify-between p-2 rounded-lg bg-slate-950 border border-slate-800">
                <span>Grounding Engine</span>
                <span className="font-mono text-cyan-400 font-bold">google_search</span>
              </div>
              <div className="flex items-center justify-between p-2 rounded-lg bg-slate-950 border border-slate-800">
                <span>Verification Scope</span>
                <span className="font-mono text-amber-400 font-bold">NCBI & ClinVar</span>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </PageLayout>
  );
}
