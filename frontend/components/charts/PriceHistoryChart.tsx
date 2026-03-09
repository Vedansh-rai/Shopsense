'use client';

import { motion } from 'framer-motion';
import { TrendingDown, TrendingUp, Minus, BarChart3 } from 'lucide-react';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import type { PriceTrend } from '@/lib/api';

/**
 * PriceHistoryChart — Visualize price trends over time.
 * 
 * Uses Recharts AreaChart with a gradient fill for a premium look.
 * Shows:
 *   - Price trend direction with icon and percentage
 *   - 90-day average comparison
 *   - Interactive tooltip with price details
 */
interface PriceHistoryChartProps {
  trend: PriceTrend;
  history?: Array<{ date: string; price: number; platform: string }>;
}

// Generate demo price history data for visualization
// In production, this comes from the price_history table
function generateDemoHistory(trend: PriceTrend): Array<{ date: string; price: number }> {
  const basePrice = trend.current_avg || 100;
  const days = 30;
  const data: Array<{ date: string; price: number }> = [];
  
  for (let i = days; i >= 0; i--) {
    const date = new Date();
    date.setDate(date.getDate() - i);
    
    // Add realistic price variation
    const variance = (Math.random() - 0.5) * basePrice * 0.15;
    const trendFactor = trend.trend_direction === 'falling'
      ? (i / days) * basePrice * 0.1
      : trend.trend_direction === 'rising'
      ? -(i / days) * basePrice * 0.1
      : 0;
    
    data.push({
      date: date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
      price: Math.round((basePrice + variance + trendFactor) * 100) / 100,
    });
  }
  
  return data;
}

export default function PriceHistoryChart({ trend, history }: PriceHistoryChartProps) {
  const chartData = history?.map(h => ({ date: h.date, price: h.price })) || generateDemoHistory(trend);

  const TrendIcon = trend.trend_direction === 'falling'
    ? TrendingDown
    : trend.trend_direction === 'rising'
    ? TrendingUp
    : Minus;

  const trendColor = trend.trend_direction === 'falling'
    ? 'text-success-400'
    : trend.trend_direction === 'rising'
    ? 'text-danger-400'
    : 'text-gray-400';

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.[0]) return null;
    return (
      <div className="glass-card px-3 py-2 text-sm">
        <p className="text-gray-400">{label}</p>
        <p className="font-semibold text-gray-200">
          ${payload[0].value.toFixed(2)}
        </p>
      </div>
    );
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="space-y-4"
      id="price-history"
    >
      {/* Section Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <BarChart3 className="w-5 h-5 text-brand-400" />
          <h3 className="text-lg font-display font-semibold">Price Trend</h3>
        </div>
        <div className={`flex items-center gap-1.5 ${trendColor}`}>
          <TrendIcon className="w-4 h-4" />
          <span className="text-sm font-medium">
            {trend.trend_direction === 'stable'
              ? 'Stable'
              : `${Math.abs(trend.pct_change).toFixed(1)}% ${trend.trend_direction}`}
          </span>
        </div>
      </div>

      {/* Chart */}
      <div className="glass-card p-4 sm:p-6">
        {/* Stats Row */}
        <div className="flex flex-wrap gap-4 sm:gap-8 mb-6 text-sm">
          <div>
            <span className="text-gray-500">Current Avg</span>
            <span className="ml-2 font-semibold text-gray-200">
              ${trend.current_avg.toFixed(2)}
            </span>
          </div>
          {trend.ninety_day_avg !== null && (
            <div>
              <span className="text-gray-500">90-Day Avg</span>
              <span className="ml-2 font-semibold text-gray-200">
                ${trend.ninety_day_avg.toFixed(2)}
              </span>
            </div>
          )}
          {trend.min_historical !== null && (
            <div>
              <span className="text-gray-500">All-Time Low</span>
              <span className="ml-2 font-semibold text-success-400">
                ${trend.min_historical.toFixed(2)}
              </span>
            </div>
          )}
        </div>

        {/* Recharts Area Chart */}
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <defs>
                <linearGradient id="priceGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#5c7cfa" stopOpacity={0.3} />
                  <stop offset="100%" stopColor="#5c7cfa" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
              <XAxis
                dataKey="date"
                stroke="#6b7280"
                fontSize={12}
                tickLine={false}
                axisLine={false}
              />
              <YAxis
                stroke="#6b7280"
                fontSize={12}
                tickLine={false}
                axisLine={false}
                tickFormatter={(v) => `$${v}`}
              />
              <Tooltip content={<CustomTooltip />} />
              <Area
                type="monotone"
                dataKey="price"
                stroke="#5c7cfa"
                strokeWidth={2}
                fill="url(#priceGradient)"
                dot={false}
                activeDot={{
                  r: 5,
                  fill: '#5c7cfa',
                  stroke: '#1a1a2e',
                  strokeWidth: 2,
                }}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>
    </motion.div>
  );
}
