'use client';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState } from 'react';

/**
 * Providers wrapper — sets up React Query for the entire application.
 * 
 * WHY React Query?
 *   - Automatic caching + deduplication of API calls
 *   - Built-in polling (perfect for our async job results)
 *   - Optimistic updates for alert creation/deletion
 *   - Error/retry handling out of the box
 */
export function Providers({ children }: { children: React.ReactNode }) {
  // Create QueryClient in state to avoid shared state between requests
  // (important for SSR, even though we're mostly CSR)
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30 * 1000,          // 30 seconds before data is "stale"
            retry: 2,                       // Retry failed requests twice
            refetchOnWindowFocus: false,    // Don't refetch when user switches tabs
          },
        },
      })
  );

  return (
    <QueryClientProvider client={queryClient}>
      {children}
    </QueryClientProvider>
  );
}
