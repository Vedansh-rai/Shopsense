'use client';

import { motion } from 'framer-motion';
import { ThumbsUp, ThumbsDown, MessageSquare, Star, Shield } from 'lucide-react';
import type { ReviewSummary } from '@/lib/api';

/**
 * ReviewInsights — AI-summarized review analysis visualization.
 * 
 * Displays:
 *   - Sentiment score as a gradient bar
 *   - Quality score out of 10
 *   - Pros list with frequency percentages
 *   - Cons list with frequency percentages
 *   - Common use cases
 *   - Verified purchase ratio
 */
interface ReviewInsightsProps {
  summary: ReviewSummary;
}

export default function ReviewInsights({ summary }: ReviewInsightsProps) {
  const sentimentPct = Math.round(summary.overall_sentiment * 100);
  const verifiedPct = Math.round(summary.verified_purchase_ratio * 100);

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="space-y-4"
      id="review-insights"
    >
      {/* Section Header */}
      <div className="flex items-center gap-2">
        <MessageSquare className="w-5 h-5 text-accent-400" />
        <h3 className="text-lg font-display font-semibold">Review Analysis</h3>
        <span className="text-sm text-gray-500">
          ({summary.total_reviews_analyzed} reviews analyzed)
        </span>
      </div>

      {/* Score Cards Row */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {/* Sentiment */}
        <div className="stat-card">
          <span className={`stat-value ${
            sentimentPct >= 70 ? 'text-success-400' :
            sentimentPct >= 40 ? 'text-warning-400' : 'text-danger-400'
          }`}>
            {sentimentPct}%
          </span>
          <span className="stat-label">Positive</span>
        </div>

        {/* Quality */}
        <div className="stat-card">
          <span className={`stat-value ${
            summary.quality_score >= 7 ? 'text-success-400' :
            summary.quality_score >= 4 ? 'text-warning-400' : 'text-danger-400'
          }`}>
            {summary.quality_score.toFixed(1)}
          </span>
          <span className="stat-label">Quality / 10</span>
        </div>

        {/* Verified */}
        <div className="stat-card">
          <div className="flex items-center gap-1">
            <Shield className="w-4 h-4 text-brand-400" />
            <span className="stat-value text-brand-300">{verifiedPct}%</span>
          </div>
          <span className="stat-label">Verified</span>
        </div>

        {/* Total Reviews */}
        <div className="stat-card">
          <span className="stat-value text-gray-300">
            {summary.total_reviews_analyzed}
          </span>
          <span className="stat-label">Reviews</span>
        </div>
      </div>

      {/* Sentiment Bar */}
      <div className="glass-card p-4">
        <div className="flex items-center justify-between text-sm mb-2">
          <span className="text-gray-400">Overall Sentiment</span>
          <span className={`font-semibold ${
            sentimentPct >= 70 ? 'text-success-400' :
            sentimentPct >= 40 ? 'text-warning-400' : 'text-danger-400'
          }`}>
            {sentimentPct >= 70 ? '😊 Positive' :
             sentimentPct >= 40 ? '😐 Mixed' : '😞 Negative'}
          </span>
        </div>
        <div className="h-3 bg-gray-800 rounded-full overflow-hidden">
          <motion.div
            initial={{ width: 0 }}
            animate={{ width: `${sentimentPct}%` }}
            transition={{ duration: 1, ease: 'easeOut' }}
            className={`h-full rounded-full ${
              sentimentPct >= 70 ? 'bg-gradient-to-r from-success-400 to-success-500' :
              sentimentPct >= 40 ? 'bg-gradient-to-r from-warning-400 to-warning-500' :
              'bg-gradient-to-r from-danger-400 to-danger-500'
            }`}
          />
        </div>
      </div>

      {/* Pros & Cons */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {/* Pros */}
        <div className="glass-card p-5">
          <div className="flex items-center gap-2 mb-3">
            <ThumbsUp className="w-4 h-4 text-success-400" />
            <h4 className="font-semibold text-success-400">Pros</h4>
          </div>
          <div className="space-y-2.5">
            {summary.pros.map((pro, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: i * 0.1 }}
                className="flex items-start gap-2"
              >
                <span className="text-success-400 mt-0.5 text-sm">✓</span>
                <div className="flex-1">
                  <span className="text-sm text-gray-300">{pro.point}</span>
                  <div className="flex items-center gap-2 mt-1">
                    <div className="flex-1 h-1 bg-gray-800 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-success-400/60 rounded-full"
                        style={{ width: `${pro.frequency_pct}%` }}
                      />
                    </div>
                    <span className="text-xs text-gray-500 w-8">{pro.frequency_pct}%</span>
                  </div>
                </div>
              </motion.div>
            ))}
            {summary.pros.length === 0 && (
              <p className="text-sm text-gray-500 italic">No pros identified</p>
            )}
          </div>
        </div>

        {/* Cons */}
        <div className="glass-card p-5">
          <div className="flex items-center gap-2 mb-3">
            <ThumbsDown className="w-4 h-4 text-danger-400" />
            <h4 className="font-semibold text-danger-400">Cons</h4>
          </div>
          <div className="space-y-2.5">
            {summary.cons.map((con, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: i * 0.1 }}
                className="flex items-start gap-2"
              >
                <span className="text-danger-400 mt-0.5 text-sm">✕</span>
                <div className="flex-1">
                  <span className="text-sm text-gray-300">{con.point}</span>
                  <div className="flex items-center gap-2 mt-1">
                    <div className="flex-1 h-1 bg-gray-800 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-danger-400/60 rounded-full"
                        style={{ width: `${con.frequency_pct}%` }}
                      />
                    </div>
                    <span className="text-xs text-gray-500 w-8">{con.frequency_pct}%</span>
                  </div>
                </div>
              </motion.div>
            ))}
            {summary.cons.length === 0 && (
              <p className="text-sm text-gray-500 italic">No cons identified</p>
            )}
          </div>
        </div>
      </div>

      {/* Common Use Cases */}
      {summary.common_use_cases.length > 0 && (
        <div className="glass-card p-4">
          <h4 className="text-sm font-medium text-gray-400 mb-3">Common Use Cases</h4>
          <div className="flex flex-wrap gap-2">
            {summary.common_use_cases.map((useCase, i) => (
              <span
                key={i}
                className="px-3 py-1 rounded-full bg-brand-500/10 border border-brand-500/20 text-brand-300 text-sm"
              >
                {useCase}
              </span>
            ))}
          </div>
        </div>
      )}
    </motion.div>
  );
}
