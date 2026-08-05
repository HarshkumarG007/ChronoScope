import React, { lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Navbar } from './components/Navbar';
import { useAuthStore } from './store/authStore';

// Lazy-load all pages for code-splitting
const Dashboard = lazy(() => import('./pages/Dashboard'));
const CaseDetail = lazy(() => import('./pages/CaseDetail'));
const GraphExplorer = lazy(() => import('./pages/GraphExplorer'));
const Explainability = lazy(() => import('./pages/Explainability'));
const ReportView = lazy(() => import('./pages/ReportView'));
const AuditLog = lazy(() => import('./pages/AuditLog'));
const Login = lazy(() => import('./pages/Login'));

/** Guard: redirect to /login if not authenticated. */
function RequireAuth({ children }: { children: React.ReactNode }) {
  const token = useAuthStore((s) => s.token);
  if (!token) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

/** Full-screen loading spinner. */
function PageLoader() {
  return (
    <div className="flex items-center justify-center h-screen bg-surface">
      <div className="w-8 h-8 border-2 border-accent-cyan border-t-transparent rounded-full animate-spin" />
    </div>
  );
}

export default function App() {
  const token = useAuthStore((s) => s.token);

  return (
    <BrowserRouter>
      <div className="min-h-screen flex flex-col bg-surface">
        {token && <Navbar />}
        <main className="flex-1">
          <Suspense fallback={<PageLoader />}>
            <Routes>
              <Route path="/login" element={<Login />} />
              <Route path="/" element={<RequireAuth><Dashboard /></RequireAuth>} />
              <Route path="/cases/:id" element={<RequireAuth><CaseDetail /></RequireAuth>} />
              <Route path="/cases/:id/graph" element={<RequireAuth><GraphExplorer /></RequireAuth>} />
              <Route path="/cases/:id/explainability" element={<RequireAuth><Explainability /></RequireAuth>} />
              <Route path="/cases/:id/report" element={<RequireAuth><ReportView /></RequireAuth>} />
              <Route path="/audit" element={<RequireAuth><AuditLog /></RequireAuth>} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </main>
      </div>
    </BrowserRouter>
  );
}
