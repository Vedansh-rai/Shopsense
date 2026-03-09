/**
 * API Client — Centralized HTTP layer for all backend communication.
 * 
 * WHY a dedicated client instead of fetch() everywhere?
 *   - Consistent error handling across all endpoints
 *   - Automatic JWT injection from Zustand store
 *   - Request/response logging for debugging
 *   - Base URL configuration (dev proxy vs production domain)
 *   - TypeScript types for all request/response shapes
 */

import axios, { AxiosInstance, AxiosError } from 'axios';

// Types matching our FastAPI Pydantic schemas
export interface APIResponse<T = any> {
  success: boolean;
  request_id: string;
  data: T;
  errors: Array<{ agent?: string; message: string }>;
  metadata: Record<string, any>;
}

export interface AnalyzeResult {
  product: {
    name: string | null;
    category: string | null;
    brand: string | null;
  };
  prices: {
    normalized: NormalizedPrice[];
    best_price: NormalizedPrice | null;
    stats: PriceStats | null;
    trend: PriceTrend | null;
  };
  reviews: {
    summary: ReviewSummary | null;
    count: number;
  };
  recommendation: Recommendation | null;
  similar_products: any[];
  search_queries_used: string[];
  errors: Array<{ agent: string; message: string }>;
  metadata: {
    total_time_ms: number;
    agents_run: string[];
    agents_failed: string[];
    llm_tokens_used: number;
    estimated_cost_usd: number;
    has_partial_data: boolean;
    data_completeness: Record<string, boolean>;
  };
}

export interface NormalizedPrice {
  product_title: string;
  price_usd: number;
  original_price: number;
  original_currency: string;
  platform: string;
  url: string;
  is_outlier: boolean;
  percentile: number | null;
}

export interface PriceStats {
  min: number;
  max: number;
  mean: number;
  median: number;
  count: number;
  stdev?: number;
}

export interface PriceTrend {
  current_avg: number;
  ninety_day_avg: number | null;
  trend_direction: 'rising' | 'falling' | 'stable';
  pct_change: number;
  min_historical: number | null;
  max_historical: number | null;
}

export interface ReviewSummary {
  pros: Array<{ point: string; frequency_pct: number }>;
  cons: Array<{ point: string; frequency_pct: number }>;
  overall_sentiment: number;
  verified_purchase_ratio: number;
  common_use_cases: string[];
  quality_score: number;
  total_reviews_analyzed: number;
}

export interface Recommendation {
  verdict: 'BUY' | 'CONSIDER' | 'SKIP';
  score: number;
  bullets: string[];
  confidence: number;
}

export interface JobStatus {
  job_id: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  progress: number;
  result: AnalyzeResult | null;
  error: string | null;
}

export interface PriceHistoryPoint {
  date: string;
  price: number;
  platform: string;
  is_available: boolean;
}

// Create the axios instance
const api: AxiosInstance = axios.create({
  baseURL: '/api/v1',
  timeout: 60000, // 60s — pipeline can take a while
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor: inject auth token if available
api.interceptors.request.use((config) => {
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('shopsense_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

// Response interceptor: standardize error handling
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError<APIResponse>) => {
    if (error.response?.status === 401) {
      // Token expired — clear and redirect to login
      if (typeof window !== 'undefined') {
        localStorage.removeItem('shopsense_token');
      }
    }
    return Promise.reject(error);
  }
);

// ---------------------------------------------------------------------------
// API Functions
// ---------------------------------------------------------------------------

export const apiClient = {
  /** Start text-based product analysis */
  analyzeText: async (query: string): Promise<APIResponse> => {
    const { data } = await api.post('/analyze/text', { query });
    return data;
  },

  /** Start image-based product analysis */
  analyzeImage: async (file: File): Promise<APIResponse> => {
    const formData = new FormData();
    formData.append('file', file);
    const { data } = await api.post('/analyze/image', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },

  /** Start URL-based product analysis */
  analyzeUrl: async (url: string): Promise<APIResponse> => {
    const { data } = await api.post('/analyze/url', { url });
    return data;
  },

  /** Poll for analysis results */
  getResults: async (jobId: string): Promise<APIResponse<JobStatus>> => {
    const { data } = await api.get(`/analyze/results/${jobId}`);
    return data;
  },

  /** Create a price alert */
  createAlert: async (productId: number, targetPrice: number, alertType: string = 'both'): Promise<APIResponse> => {
    const { data } = await api.post('/alerts', {
      product_id: productId,
      target_price: targetPrice,
      alert_type: alertType,
    });
    return data;
  },

  /** List user's price alerts */
  listAlerts: async (): Promise<APIResponse> => {
    const { data } = await api.get('/alerts');
    return data;
  },

  /** Delete a price alert */
  deleteAlert: async (alertId: string): Promise<APIResponse> => {
    const { data } = await api.delete(`/alerts/${alertId}`);
    return data;
  },

  /** Get price history for an alert */
  getAlertHistory: async (alertId: string): Promise<APIResponse> => {
    const { data } = await api.get(`/alerts/${alertId}/history`);
    return data;
  },

  /** Get user dashboard */
  getDashboard: async (userId: string): Promise<APIResponse> => {
    const { data } = await api.get(`/users/${userId}/dashboard`);
    return data;
  },

  /** Health check */
  healthCheck: async (): Promise<APIResponse> => {
    const { data } = await api.get('/health');
    return data;
  },
};

export default api;
