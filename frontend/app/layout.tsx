import type { Metadata } from 'next';
import { Inter, Outfit } from 'next/font/google';
import './globals.css';
import { Providers } from './providers';

const inter = Inter({ 
  subsets: ['latin'],
  variable: '--font-inter',
});

const outfit = Outfit({ 
  subsets: ['latin'],
  variable: '--font-outfit',
});

export const metadata: Metadata = {
  title: 'ShopSense — AI Shopping Intelligence',
  description: 'Upload a product photo, paste a URL, or describe what you want. ShopSense finds the best deals, analyzes reviews, and recommends buy/skip/wait.',
  keywords: ['shopping', 'AI', 'price comparison', 'product reviews', 'deals'],
  openGraph: {
    title: 'ShopSense — AI Shopping Intelligence',
    description: 'Smart shopping decisions powered by AI',
    type: 'website',
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={`${inter.variable} ${outfit.variable}`}>
      <body className="min-h-screen">
        <Providers>
          {/* Navigation Header */}
          <nav className="fixed top-0 left-0 right-0 z-50 glass-card border-t-0 rounded-t-none border-x-0">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
              <div className="flex items-center justify-between h-16">
                {/* Logo */}
                <a href="/" className="flex items-center gap-2 group">
                  <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-brand-500 to-accent-500 flex items-center justify-center shadow-lg shadow-brand-500/20 group-hover:shadow-brand-500/40 transition-shadow">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M6 2L3 6v14a2 2 0 002 2h14a2 2 0 002-2V6l-3-4z" />
                      <line x1="3" y1="6" x2="21" y2="6" />
                      <path d="M16 10a4 4 0 01-8 0" />
                    </svg>
                  </div>
                  <span className="font-display font-bold text-xl gradient-text">
                    ShopSense
                  </span>
                </a>

                {/* Nav Links */}
                <div className="hidden sm:flex items-center gap-6">
                  <a href="/" className="text-sm text-gray-400 hover:text-gray-100 transition-colors">
                    Search
                  </a>
                  <a href="/dashboard" className="text-sm text-gray-400 hover:text-gray-100 transition-colors">
                    Dashboard
                  </a>
                  <button className="btn-primary text-sm py-2 px-4">
                    Sign In
                  </button>
                </div>
              </div>
            </div>
          </nav>

          {/* Main Content — offset for fixed navbar */}
          <main className="pt-20 min-h-screen">
            {children}
          </main>

          {/* Footer */}
          <footer className="border-t border-gray-800/50 mt-20">
            <div className="max-w-7xl mx-auto px-4 py-8 text-center text-sm text-gray-500">
              <p>ShopSense — AI-Powered Shopping Intelligence Platform</p>
              <p className="mt-1 text-gray-600">Built for smarter purchasing decisions</p>
            </div>
          </footer>
        </Providers>
      </body>
    </html>
  );
}
