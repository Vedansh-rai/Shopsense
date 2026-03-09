/**
 * React Query Hooks — Typed hooks for API data fetching.
 * 
 * These hooks abstract away the fetching logic and provide:
 *   - Automatic caching and deduplication
 *   - Loading/error states
 *   - Polling for async job results
 *   - Type-safe data access
 */

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient, type JobStatus, type APIResponse } from '@/lib/api';
import { useAppStore } from '@/store/app-store';

/**
 * Poll for analysis results until job completes or fails.
 * 
 * refetchInterval: poll every 2 seconds while status is 'processing'
 * enabled: only poll when we have a valid jobId
 */
export function useJobResults(jobId: string | null) {
  const setResult = useAppStore((s) => s.setResult);
  const stopAnalysis = useAppStore((s) => s.stopAnalysis);

  return useQuery({
    queryKey: ['job-results', jobId],
    queryFn: async () => {
      if (!jobId) throw new Error('No job ID');
      return apiClient.getResults(jobId);
    },
    enabled: !!jobId,
    refetchInterval: (query) => {
      const data = query.state.data;
      if (!data) return 2000;
      const status = (data.data as JobStatus)?.status;
      // Stop polling when job is done
      if (status === 'completed' || status === 'failed') {
        if (status === 'completed') {
          setResult((data.data as JobStatus).result);
        } else {
          stopAnalysis();
        }
        return false;
      }
      return 2000; // Continue polling every 2s
    },
  });
}

/**
 * Start a text-based analysis.
 */
export function useAnalyzeText() {
  const startAnalysis = useAppStore((s) => s.startAnalysis);
  const addNotification = useAppStore((s) => s.addNotification);

  return useMutation({
    mutationFn: (query: string) => apiClient.analyzeText(query),
    onSuccess: (data) => {
      const jobId = data.data?.job_id;
      if (jobId) {
        startAnalysis(jobId);
      }
    },
    onError: (error: any) => {
      addNotification({
        type: 'error',
        title: 'Analysis Failed',
        message: error.response?.data?.errors?.[0]?.message || 'Something went wrong',
      });
    },
  });
}

/**
 * Start an image-based analysis.
 */
export function useAnalyzeImage() {
  const startAnalysis = useAppStore((s) => s.startAnalysis);

  return useMutation({
    mutationFn: (file: File) => apiClient.analyzeImage(file),
    onSuccess: (data) => {
      const jobId = data.data?.job_id;
      if (jobId) startAnalysis(jobId);
    },
  });
}

/**
 * Start a URL-based analysis.
 */
export function useAnalyzeUrl() {
  const startAnalysis = useAppStore((s) => s.startAnalysis);

  return useMutation({
    mutationFn: (url: string) => apiClient.analyzeUrl(url),
    onSuccess: (data) => {
      const jobId = data.data?.job_id;
      if (jobId) startAnalysis(jobId);
    },
  });
}

/**
 * Create a price alert.
 */
export function useCreateAlert() {
  const queryClient = useQueryClient();
  const addNotification = useAppStore((s) => s.addNotification);

  return useMutation({
    mutationFn: ({ productId, targetPrice }: { productId: number; targetPrice: number }) =>
      apiClient.createAlert(productId, targetPrice),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['alerts'] });
      addNotification({
        type: 'success',
        title: 'Alert Created',
        message: "We'll notify you when the price drops!",
      });
    },
  });
}

/**
 * List user's price alerts.
 */
export function useAlerts() {
  return useQuery({
    queryKey: ['alerts'],
    queryFn: () => apiClient.listAlerts(),
  });
}

/**
 * Get user dashboard data.
 */
export function useDashboard(userId: string | null) {
  return useQuery({
    queryKey: ['dashboard', userId],
    queryFn: () => apiClient.getDashboard(userId!),
    enabled: !!userId,
  });
}
