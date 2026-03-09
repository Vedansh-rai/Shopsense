/**
 * Zustand Store — Global client state management.
 * 
 * WHY Zustand over Redux or Context?
 *   - Zero boilerplate: no actions, reducers, or providers
 *   - TypeScript-first: perfect type inference out of the box
 *   - Small: 1KB vs Redux's 7KB
 *   - No Context wrapper needed: direct import and use
 *   
 * This store manages UI state that doesn't belong in React Query
 * (which handles server state). Examples:
 *   - Current search input
 *   - Active tab selection
 *   - Theme preferences
 *   - Toast notifications
 */

import { create } from 'zustand';
import type { AnalyzeResult, JobStatus } from '@/lib/api';

interface Notification {
  id: string;
  type: 'success' | 'error' | 'info' | 'price_drop';
  title: string;
  message: string;
  timestamp: number;
}

interface AppState {
  // --- Search State ---
  searchQuery: string;
  searchType: 'text' | 'image' | 'url';
  currentJobId: string | null;
  isAnalyzing: boolean;
  currentResult: AnalyzeResult | null;

  // --- UI State ---
  activeTab: 'prices' | 'reviews' | 'recommendation';
  sidebarOpen: boolean;

  // --- Notifications ---
  notifications: Notification[];

  // --- Actions ---
  setSearchQuery: (query: string) => void;
  setSearchType: (type: 'text' | 'image' | 'url') => void;
  startAnalysis: (jobId: string) => void;
  setResult: (result: AnalyzeResult | null) => void;
  stopAnalysis: () => void;
  setActiveTab: (tab: 'prices' | 'reviews' | 'recommendation') => void;
  toggleSidebar: () => void;
  addNotification: (notification: Omit<Notification, 'id' | 'timestamp'>) => void;
  removeNotification: (id: string) => void;
  clearNotifications: () => void;
}

export const useAppStore = create<AppState>((set) => ({
  // --- Initial State ---
  searchQuery: '',
  searchType: 'text',
  currentJobId: null,
  isAnalyzing: false,
  currentResult: null,
  activeTab: 'prices',
  sidebarOpen: false,
  notifications: [],

  // --- Search Actions ---
  setSearchQuery: (query) => set({ searchQuery: query }),
  setSearchType: (type) => set({ searchType: type }),
  
  startAnalysis: (jobId) =>
    set({ currentJobId: jobId, isAnalyzing: true, currentResult: null }),
  
  setResult: (result) =>
    set({ currentResult: result, isAnalyzing: false }),
  
  stopAnalysis: () =>
    set({ isAnalyzing: false, currentJobId: null }),

  // --- UI Actions ---
  setActiveTab: (tab) => set({ activeTab: tab }),
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),

  // --- Notification Actions ---
  addNotification: (notification) =>
    set((state) => ({
      notifications: [
        ...state.notifications,
        {
          ...notification,
          id: Math.random().toString(36).slice(2, 9),
          timestamp: Date.now(),
        },
      ].slice(-5), // Keep max 5 notifications
    })),
  
  removeNotification: (id) =>
    set((state) => ({
      notifications: state.notifications.filter((n) => n.id !== id),
    })),
  
  clearNotifications: () => set({ notifications: [] }),
}));
