'use client';

import { motion } from 'framer-motion';
import { ExternalLink, TrendingDown, Tag, BarChart3 } from 'lucide-react';
import type { NormalizedPrice, PriceStats } from '@/lib/api';

/**
 * PriceTable — Display normalized prices across retailers.
 * 
 * Features:
 *   - Best price highlighting with gradient border
 *   - External links to retailer pages
 *   - Price stat summary cards (min, max, median, mean)
 *   - Sorted by price ascending (best deals first)
 */
interface PriceTableProps {
  prices: NormalizedPrice[];
  bestPrice: NormalizedPrice | null;
  stats: PriceStats | null;
}

export default function PriceTable({ prices, bestPrice, stats }: PriceTableProps) {
  const sortedPrices = [...prices].sort((a, b) => a.price_usd - b.price_usd);

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="space-y-4"
      id="price-comparison"
    >
      {/* Section Header */}
      <div className="flex items-center gap-2">
        <Tag className="w-5 h-5 text-brand-400" />
        <h3 className="text-lg font-display font-semibold">Price Comparison</h3>
        <span className="text-sm text-gray-500">({prices.length} listings)</span>
      </div>

      {/* Stats Row */}
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { label: 'Lowest', value: `$${stats.min.toFixed(2)}`, color: 'text-success-400' },
            { label: 'Average', value: `$${stats.mean.toFixed(2)}`, color: 'text-gray-300' },
            { label: 'Median', value: `$${stats.median.toFixed(2)}`, color: 'text-gray-300' },
            { label: 'Highest', value: `$${stats.max.toFixed(2)}`, color: 'text-danger-400' },
          ].map((stat) => (
            <div key={stat.label} className="stat-card">
              <span className={`stat-value text-xl ${stat.color}`}>{stat.value}</span>
              <span className="stat-label">{stat.label}</span>
            </div>
          ))}
        </div>
      )}

      {/* Price List */}
      <div className="glass-card overflow-hidden">
        <div className="divide-y divide-gray-800/50">
          {sortedPrices.map((price, index) => {
            const isBest = bestPrice && price.url === bestPrice.url;
            return (
              <motion.div
                key={price.url || index}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: index * 0.05 }}
                className={`
                  flex items-center justify-between p-4 
                  hover:bg-gray-800/30 transition-colors
                  ${isBest ? 'bg-success-500/5 border-l-2 border-l-success-400' : ''}
                `}
              >
                <div className="flex items-center gap-4">
                  {/* Rank */}
                  <span className={`
                    w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold
                    ${index === 0 ? 'bg-success-500/20 text-success-400' : 'bg-gray-800 text-gray-500'}
                  `}>
                    {index + 1}
                  </span>

                  {/* Product Info */}
                  <div>
                    <div className="text-sm font-medium text-gray-200 line-clamp-1">
                      {price.product_title}
                    </div>
                    <div className="text-xs text-gray-500 mt-0.5">
                      {price.platform || 'Unknown retailer'}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-4">
                  {/* Price */}
                  <div className="text-right">
                    <div className={`text-lg font-bold font-display ${
                      isBest ? 'text-success-400' : 'text-gray-200'
                    }`}>
                      ${price.price_usd.toFixed(2)}
                    </div>
                    {isBest && (
                      <div className="flex items-center gap-1 text-xs text-success-400">
                        <TrendingDown className="w-3 h-3" />
                        Best Price
                      </div>
                    )}
                  </div>

                  {/* External Link */}
                  {price.url && (
                    <a
                      href={price.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="p-2 rounded-lg hover:bg-gray-700 transition-colors"
                      aria-label={`View on ${price.platform}`}
                    >
                      <ExternalLink className="w-4 h-4 text-gray-500 hover:text-brand-400" />
                    </a>
                  )}
                </div>
              </motion.div>
            );
          })}
        </div>
      </div>
    </motion.div>
  );
}
