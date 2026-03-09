'use client';

import { useState } from 'react';
import { motion } from 'framer-motion';
import { Search, Camera, Link, ArrowRight, Sparkles, TrendingDown, Star, Zap } from 'lucide-react';
import ImageDropzone from '@/components/upload/ImageDropzone';
import { useAppStore } from '@/store/app-store';
import { useAnalyzeText, useAnalyzeUrl, useAnalyzeImage, useJobResults } from '@/lib/hooks';
import PriceTable from '@/components/results/PriceTable';
import ReviewInsights from '@/components/results/ReviewInsights';
import RecommendationCard from '@/components/results/RecommendationCard';
import PriceHistoryChart from '@/components/charts/PriceHistoryChart';

/**
 * Home Page — The main search interface for ShopSense.
 * 
 * Three input modes: text search, image upload, URL paste.
 * Results are displayed inline below the search bar once available.
 */
export default function HomePage() {
  const [inputMode, setInputMode] = useState<'text' | 'image' | 'url'>('text');
  const [textInput, setTextInput] = useState('');
  const [urlInput, setUrlInput] = useState('');

  const { currentJobId, isAnalyzing, currentResult } = useAppStore();

  const analyzeText = useAnalyzeText();
  const analyzeUrl = useAnalyzeUrl();
  const analyzeImage = useAnalyzeImage();

  // Poll for results when we have a job ID
  useJobResults(currentJobId);

  const handleTextSubmit = () => {
    if (textInput.trim().length >= 2) {
      analyzeText.mutate(textInput.trim());
    }
  };

  const handleUrlSubmit = () => {
    if (urlInput.trim().startsWith('http')) {
      analyzeUrl.mutate(urlInput.trim());
    }
  };

  const handleImageUpload = (file: File) => {
    analyzeImage.mutate(file);
  };

  const inputModes = [
    { key: 'text' as const, icon: Search, label: 'Search' },
    { key: 'image' as const, icon: Camera, label: 'Image' },
    { key: 'url' as const, icon: Link, label: 'URL' },
  ];

  return (
    <div className="max-w-5xl mx-auto px-4 py-8 sm:py-16">
      {/* Hero Section */}
      <motion.div
        initial={{ opacity: 0, y: 30 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, ease: 'easeOut' }}
        className="text-center mb-12"
      >
        <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-brand-500/10 border border-brand-500/20 text-brand-400 text-sm font-medium mb-6">
          <Sparkles className="w-4 h-4" />
          AI-Powered Shopping Intelligence
        </div>

        <h1 className="text-4xl sm:text-6xl font-display font-bold mb-4 text-balance">
          Shop{' '}
          <span className="gradient-text">Smarter</span>
          {', '}Not Harder
        </h1>
        <p className="text-lg text-gray-400 max-w-2xl mx-auto text-balance">
          Upload a photo, paste a URL, or describe what you want.
          ShopSense finds the best deals, analyzes reviews, and tells you
          whether to <span className="text-success-400 font-semibold">buy</span>,{' '}
          <span className="text-warning-400 font-semibold">wait</span>, or{' '}
          <span className="text-danger-400 font-semibold">skip</span>.
        </p>
      </motion.div>

      {/* Input Mode Tabs */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.2 }}
        className="glass-card p-2 max-w-xl mx-auto mb-6"
      >
        <div className="flex gap-1">
          {inputModes.map(({ key, icon: Icon, label }) => (
            <button
              key={key}
              onClick={() => setInputMode(key)}
              className={`flex-1 flex items-center justify-center gap-2 py-2.5 rounded-xl text-sm font-medium transition-all duration-200 ${
                inputMode === key
                  ? 'bg-brand-600 text-white shadow-lg shadow-brand-600/20'
                  : 'text-gray-400 hover:text-gray-200 hover:bg-gray-800/50'
              }`}
            >
              <Icon className="w-4 h-4" />
              {label}
            </button>
          ))}
        </div>
      </motion.div>

      {/* Search Input */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.3 }}
        className="max-w-2xl mx-auto mb-16"
      >
        {inputMode === 'text' && (
          <div className="relative">
            <input
              type="text"
              placeholder="Describe what you're looking for... e.g. 'Sony WH-1000XM5 headphones'"
              value={textInput}
              onChange={(e) => setTextInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleTextSubmit()}
              className="input-field pr-14 text-lg py-4"
              id="search-input"
            />
            <button
              onClick={handleTextSubmit}
              disabled={isAnalyzing || textInput.trim().length < 2}
              className="absolute right-2 top-1/2 -translate-y-1/2 p-2.5 rounded-lg bg-brand-600 hover:bg-brand-500 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
            >
              {isAnalyzing ? (
                <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              ) : (
                <ArrowRight className="w-5 h-5 text-white" />
              )}
            </button>
          </div>
        )}

        {inputMode === 'image' && (
          <ImageDropzone onFileAccepted={handleImageUpload} isLoading={isAnalyzing} />
        )}

        {inputMode === 'url' && (
          <div className="relative">
            <input
              type="url"
              placeholder="Paste a product URL from Amazon, eBay, or any retailer..."
              value={urlInput}
              onChange={(e) => setUrlInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleUrlSubmit()}
              className="input-field pr-14 text-lg py-4"
              id="url-input"
            />
            <button
              onClick={handleUrlSubmit}
              disabled={isAnalyzing || !urlInput.trim().startsWith('http')}
              className="absolute right-2 top-1/2 -translate-y-1/2 p-2.5 rounded-lg bg-brand-600 hover:bg-brand-500 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
            >
              {isAnalyzing ? (
                <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              ) : (
                <ArrowRight className="w-5 h-5 text-white" />
              )}
            </button>
          </div>
        )}

        {/* Loading State */}
        {isAnalyzing && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="mt-6 text-center"
          >
            <div className="inline-flex items-center gap-3 px-6 py-3 rounded-xl bg-brand-500/10 border border-brand-500/20">
              <div className="w-5 h-5 border-2 border-brand-400/30 border-t-brand-400 rounded-full animate-spin" />
              <span className="text-brand-300 text-sm font-medium">
                Analyzing product... AI agents are working on it
              </span>
            </div>
          </motion.div>
        )}
      </motion.div>

      {/* Results Section */}
      {currentResult && (
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
          className="space-y-8"
        >
          {/* Product Header */}
          <div className="glass-card p-6 text-center">
            <h2 className="text-2xl font-display font-bold mb-2">
              {currentResult.product.name || 'Product Analysis'}
            </h2>
            {currentResult.product.category && (
              <span className="text-sm text-gray-400">
                {currentResult.product.brand && `${currentResult.product.brand} · `}
                {currentResult.product.category}
              </span>
            )}
          </div>

          {/* Recommendation Card */}
          {currentResult.recommendation && (
            <RecommendationCard recommendation={currentResult.recommendation} />
          )}

          {/* Price Table */}
          {currentResult.prices.normalized.length > 0 && (
            <PriceTable
              prices={currentResult.prices.normalized}
              bestPrice={currentResult.prices.best_price}
              stats={currentResult.prices.stats}
            />
          )}

          {/* Price History Chart */}
          {currentResult.prices.trend && (
            <PriceHistoryChart trend={currentResult.prices.trend} />
          )}

          {/* Review Insights */}
          {currentResult.reviews.summary && (
            <ReviewInsights summary={currentResult.reviews.summary} />
          )}

          {/* Pipeline Metadata */}
          <div className="glass-card p-4">
            <div className="flex flex-wrap gap-4 justify-center text-sm text-gray-500">
              <span>⏱ {(currentResult.metadata.total_time_ms / 1000).toFixed(1)}s</span>
              <span>🤖 {currentResult.metadata.agents_run?.length || 0} agents</span>
              <span>🪙 {currentResult.metadata.llm_tokens_used?.toLocaleString() || 0} tokens</span>
              <span>💰 ${currentResult.metadata.estimated_cost_usd?.toFixed(4) || '0.00'}</span>
              {currentResult.metadata.has_partial_data && (
                <span className="text-warning-400">⚠ Partial results</span>
              )}
            </div>
          </div>
        </motion.div>
      )}

      {/* Feature Cards (shown when no results) */}
      {!currentResult && !isAnalyzing && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.5, delay: 0.5 }}
          className="grid grid-cols-1 sm:grid-cols-3 gap-6 max-w-4xl mx-auto"
        >
          {[
            {
              icon: TrendingDown,
              title: 'Price Intelligence',
              desc: 'Compare prices across retailers with trend analysis',
              color: 'text-brand-400',
              bgColor: 'bg-brand-500/10',
            },
            {
              icon: Star,
              title: 'Review Analysis',
              desc: 'AI-summarized pros, cons, and sentiment scores',
              color: 'text-accent-400',
              bgColor: 'bg-accent-500/10',
            },
            {
              icon: Zap,
              title: 'Smart Recommendations',
              desc: 'Data-driven buy, skip, or wait verdicts',
              color: 'text-success-400',
              bgColor: 'bg-success-500/10',
            },
          ].map((feature) => (
            <div
              key={feature.title}
              className="glass-card-hover p-6 text-center group cursor-default"
            >
              <div className={`inline-flex p-3 rounded-xl ${feature.bgColor} mb-4 group-hover:scale-110 transition-transform`}>
                <feature.icon className={`w-6 h-6 ${feature.color}`} />
              </div>
              <h3 className="font-display font-semibold text-gray-200 mb-2">
                {feature.title}
              </h3>
              <p className="text-sm text-gray-500">{feature.desc}</p>
            </div>
          ))}
        </motion.div>
      )}
    </div>
  );
}
