'use client';

import { motion } from 'framer-motion';
import { ShoppingCart, Clock, XCircle, CheckCircle, AlertCircle, Zap } from 'lucide-react';
import type { Recommendation } from '@/lib/api';

/**
 * RecommendationCard — The hero component showing BUY/CONSIDER/SKIP verdict.
 * 
 * This is the most visible component in the results view.
 * It uses distinct colors and icons for each verdict:
 *   - BUY: green gradient + checkmark
 *   - CONSIDER: amber/orange + clock/alert
 *   - SKIP: red gradient + X mark
 */
interface RecommendationCardProps {
  recommendation: Recommendation;
}

const verdictConfig = {
  BUY: {
    icon: CheckCircle,
    label: 'Recommended Buy',
    gradient: 'from-success-500/20 via-success-500/10 to-transparent',
    borderColor: 'border-success-500/30',
    textColor: 'text-success-400',
    bgAccent: 'bg-success-500/10',
    scoreColor: 'text-success-400',
    badgeClass: 'badge-buy',
  },
  CONSIDER: {
    icon: AlertCircle,
    label: 'Worth Considering',
    gradient: 'from-warning-500/20 via-warning-500/10 to-transparent',
    borderColor: 'border-warning-500/30',
    textColor: 'text-warning-400',
    bgAccent: 'bg-warning-500/10',
    scoreColor: 'text-warning-400',
    badgeClass: 'badge-consider',
  },
  SKIP: {
    icon: XCircle,
    label: 'Not Recommended',
    gradient: 'from-danger-500/20 via-danger-500/10 to-transparent',
    borderColor: 'border-danger-500/30',
    textColor: 'text-danger-400',
    bgAccent: 'bg-danger-500/10',
    scoreColor: 'text-danger-400',
    badgeClass: 'badge-skip',
  },
};

export default function RecommendationCard({ recommendation }: RecommendationCardProps) {
  const config = verdictConfig[recommendation.verdict];
  const Icon = config.icon;
  const confidencePct = Math.round(recommendation.confidence * 100);

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.5, ease: 'easeOut' }}
      id="recommendation-card"
    >
      <div className={`glass-card overflow-hidden border ${config.borderColor}`}>
        {/* Gradient accent at top */}
        <div className={`h-1 bg-gradient-to-r ${config.gradient.replace('to-transparent', 'to-transparent')} ${config.textColor.replace('text-', 'bg-')}`} />
        
        <div className="p-6 sm:p-8">
          {/* Header: Verdict + Score */}
          <div className="flex items-center justify-between mb-6">
            <div className="flex items-center gap-3">
              <motion.div
                initial={{ rotate: -180, opacity: 0 }}
                animate={{ rotate: 0, opacity: 1 }}
                transition={{ duration: 0.5, delay: 0.2 }}
                className={`p-3 rounded-xl ${config.bgAccent}`}
              >
                <Icon className={`w-7 h-7 ${config.textColor}`} />
              </motion.div>
              <div>
                <h3 className={`text-2xl font-display font-bold ${config.textColor}`}>
                  {recommendation.verdict}
                </h3>
                <p className="text-sm text-gray-500">{config.label}</p>
              </div>
            </div>

            {/* Score Badge */}
            <div className="text-right">
              <div className={`text-3xl font-display font-bold ${config.scoreColor}`}>
                {(recommendation.score * 10).toFixed(1)}
              </div>
              <div className="text-xs text-gray-500 uppercase tracking-wider">Score / 10</div>
            </div>
          </div>

          {/* Score Bar */}
          <div className="mb-6">
            <div className="flex items-center justify-between text-xs text-gray-500 mb-1">
              <span>0</span>
              <span>Score Breakdown</span>
              <span>10</span>
            </div>
            <div className="h-2.5 bg-gray-800 rounded-full overflow-hidden">
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${recommendation.score * 100}%` }}
                transition={{ duration: 1, ease: 'easeOut', delay: 0.3 }}
                className={`h-full rounded-full bg-gradient-to-r ${
                  recommendation.verdict === 'BUY'
                    ? 'from-success-500 to-success-400'
                    : recommendation.verdict === 'CONSIDER'
                    ? 'from-warning-500 to-warning-400'
                    : 'from-danger-500 to-danger-400'
                }`}
              />
            </div>
          </div>

          {/* Reasoning Bullets */}
          {recommendation.bullets.length > 0 && (
            <div className="space-y-3 mb-6">
              {recommendation.bullets.map((bullet, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, x: -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.4 + i * 0.15 }}
                  className="flex items-start gap-3"
                >
                  <Zap className={`w-4 h-4 mt-0.5 ${config.textColor} flex-shrink-0`} />
                  <span className="text-sm text-gray-300">{bullet}</span>
                </motion.div>
              ))}
            </div>
          )}

          {/* Confidence Footer */}
          <div className="flex items-center justify-between pt-4 border-t border-gray-800/50">
            <div className="flex items-center gap-2 text-sm text-gray-500">
              <span>AI Confidence:</span>
              <span className={`font-semibold ${
                confidencePct >= 75 ? 'text-success-400' :
                confidencePct >= 50 ? 'text-warning-400' : 'text-danger-400'
              }`}>
                {confidencePct}%
              </span>
            </div>
            <span className="text-xs text-gray-600">
              Based on prices, reviews & trends
            </span>
          </div>
        </div>
      </div>
    </motion.div>
  );
}
