import React, { useEffect } from 'react';
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom';
import { Cookbook } from './components/cookbook/Cookbook';
import { Footer } from './components/layout/Footer';
import { Navbar } from './components/layout/Navbar';
import { AnalysisProvider } from './hooks/useAnalysis';
import { ContextStudioPage } from './pages/ContextStudioPage';
import { LandingPage } from './pages/LandingPage';
import { ResultsPage } from './pages/ResultsPage';
import { UploadPage } from './pages/UploadPage';

const ScrollToTop: React.FC = () => {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, [pathname]);
  return null;
};

export const App: React.FC = () => (
  <BrowserRouter>
    <AnalysisProvider>
      <ScrollToTop />
      <div className="app-shell">
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>
        <Navbar />
        <main id="main-content" className="app-main">
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/upload" element={<UploadPage />} />
            <Route path="/studio" element={<ContextStudioPage />} />
            <Route path="/results" element={<ResultsPage />} />
            <Route path="*" element={<LandingPage />} />
          </Routes>
        </main>
        <Footer />
        <Cookbook />
      </div>
    </AnalysisProvider>
  </BrowserRouter>
);

export default App;
