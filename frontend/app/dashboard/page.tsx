'use client';

import { motion } from 'framer-motion';
import { Bell, Search, TrendingUp, Clock, DollarSign, Package } from 'lucide-react';

/**
 * Dashboard Page — User's saved searches and active price alerts.
 * 
 * Shows:
 *   - Summary stats (total searches, active alerts, savings)
 *   - Recent search history
 *   - Active price alerts with current vs target prices
 */
export default function DashboardPage() {
  // Mock data for UI demo — replaced with real data via useDashboard() hook
  const stats = [
    { icon: Search, label: 'Total Searches', value: '24', color: 'text-brand-400' },
    { icon: Bell, label: 'Active Alerts', value: '3', color: 'text-accent-400' },
    { icon: DollarSign, label: 'Est. Savings', value: '$127', color: 'text-success-400' },
    { icon: TrendingUp, label: 'Avg. Score', value: '7.8', color: 'text-brand-300' },
  ];

  const recentSearches = [
    { query: 'Sony WH-1000XM5', type: 'text', verdict: 'BUY', price: '$278', time: '2h ago' },
    { query: 'MacBook Air M3', type: 'text', verdict: 'CONSIDER', price: '$1,099', time: '5h ago' },
    { query: 'Dyson V15 Detect', type: 'url', verdict: 'SKIP', price: '$749', time: '1d ago' },
    { query: 'Product Image', type: 'image', verdict: 'BUY', price: '$45', time: '2d ago' },
  ];

  const activeAlerts = [
    { product: 'Apple AirPods Pro 2', target: 189, current: 199, platform: 'Amazon', trend: 'falling' },
    { product: 'Samsung Galaxy S24', target: 699, current: 749, platform: 'Best Buy', trend: 'stable' },
    { product: 'LG C3 55" OLED TV', target: 999, current: 1196, platform: 'Walmart', trend: 'falling' },
  ];

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      {/* Page Header */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-8"
      >
        <h1 className="text-3xl font-display font-bold gradient-text mb-2">Dashboard</h1>
        <p className="text-gray-400">Your shopping intelligence at a glance</p>
      </motion.div>

      {/* Stats Grid */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-8"
      >
        {stats.map((stat) => (
          <div key={stat.label} className="stat-card">
            <stat.icon className={`w-5 h-5 ${stat.color} mb-2`} />
            <span className={`stat-value ${stat.color}`}>{stat.value}</span>
            <span className="stat-label">{stat.label}</span>
          </div>
        ))}
      </motion.div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Recent Searches */}
        <motion.div
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.2 }}
          className="glass-card p-6"
        >
          <div className="flex items-center gap-2 mb-4">
            <Clock className="w-5 h-5 text-brand-400" />
            <h2 className="text-lg font-display font-semibold">Recent Searches</h2>
          </div>
          <div className="space-y-3">
            {recentSearches.map((search, i) => (
              <div
                key={i}
                className="flex items-center justify-between p-3 rounded-xl bg-gray-800/40 hover:bg-gray-800/60 transition-colors cursor-pointer"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-lg bg-gray-700/50 flex items-center justify-center">
                    {search.type === 'text' && <Search className="w-4 h-4 text-gray-400" />}
                    {search.type === 'url' && <Package className="w-4 h-4 text-gray-400" />}
                    {search.type === 'image' && <Package className="w-4 h-4 text-gray-400" />}
                  </div>
                  <div>
                    <div className="text-sm font-medium text-gray-200">{search.query}</div>
                    <div className="text-xs text-gray-500">{search.time}</div>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm font-medium text-gray-300">{search.price}</span>
                  <span className={`badge ${
                    search.verdict === 'BUY' ? 'badge-buy' :
                    search.verdict === 'SKIP' ? 'badge-skip' : 'badge-consider'
                  }`}>
                    {search.verdict}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </motion.div>

        {/* Active Alerts */}
        <motion.div
          initial={{ opacity: 0, x: 20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.3 }}
          className="glass-card p-6"
        >
          <div className="flex items-center gap-2 mb-4">
            <Bell className="w-5 h-5 text-accent-400" />
            <h2 className="text-lg font-display font-semibold">Active Alerts</h2>
          </div>
          <div className="space-y-3">
            {activeAlerts.map((alert, i) => (
              <div
                key={i}
                className="p-4 rounded-xl bg-gray-800/40 hover:bg-gray-800/60 transition-colors"
              >
                <div className="flex items-center justify-between mb-2">
                  <span className="text-sm font-medium text-gray-200">{alert.product}</span>
                  <span className={`text-xs font-medium ${
                    alert.trend === 'falling' ? 'text-success-400' : 'text-gray-500'
                  }`}>
                    {alert.trend === 'falling' ? '📉 Falling' : '→ Stable'}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-4 text-sm">
                    <span className="text-gray-400">
                      Target: <span className="text-success-400 font-semibold">${alert.target}</span>
                    </span>
                    <span className="text-gray-400">
                      Current: <span className="text-gray-200 font-semibold">${alert.current}</span>
                    </span>
                  </div>
                  <span className="text-xs text-gray-500">{alert.platform}</span>
                </div>
                {/* Progress bar: how close to target */}
                <div className="mt-2 h-1.5 bg-gray-700 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-brand-500 to-success-400 rounded-full transition-all duration-500"
                    style={{ width: `${Math.min(100, (alert.target / alert.current) * 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </motion.div>
      </div>
    </div>
  );
}
