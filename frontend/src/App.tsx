import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, useAuth } from './context/AuthContext';
import { AppLayout } from './layouts/AppLayout';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { DashboardPage } from './pages/DashboardPage';
import { EquipmentPage } from './pages/EquipmentPage';
import { EquipmentDetailsPage } from './pages/EquipmentDetailsPage';
import { NewInspectionPage } from './pages/NewInspectionPage';
import { ImageUploadPage } from './pages/ImageUploadPage';
import { ImageWorkspacePage } from './pages/ImageWorkspacePage';
import { ProcessingLabPage } from './pages/ProcessingLabPage';
import { FeatureExplorerPage } from './pages/FeatureExplorerPage';
import { DatasetsPage } from './pages/DatasetsPage';
import { ModelLabPage } from './pages/ModelLabPage';
import { ExperimentsPage } from './pages/ExperimentsPage';
import { EvaluationPage } from './pages/EvaluationPage';
import { AnomalyPage } from './pages/AnomalyPage';
import { ExplainabilityPage } from './pages/ExplainabilityPage';
import { ComparisonPage } from './pages/ComparisonPage';
import { AssistantPage } from './pages/AssistantPage';
import { ReportsPage } from './pages/ReportsPage';
import { ProfilePage } from './pages/ProfilePage';
import { SettingsPage } from './pages/SettingsPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, refetchOnWindowFocus: false },
  },
});

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, isLoading } = useAuth();
  if (isLoading) {
    return (
      <div className="min-h-screen bg-navy-950 flex items-center justify-center text-xs font-mono text-slate-400">
        Initializing ThermoSight AI...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
};

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route
              element={
                <ProtectedRoute>
                  <AppLayout />
                </ProtectedRoute>
              }
            >
              <Route path="/" element={<DashboardPage />} />
              <Route path="/equipment" element={<EquipmentPage />} />
              <Route path="/equipment/:id" element={<EquipmentDetailsPage />} />
              <Route path="/inspections/new" element={<NewInspectionPage />} />
              <Route path="/upload" element={<ImageUploadPage />} />
              <Route path="/workspace" element={<ImageWorkspacePage />} />
              <Route path="/workspace/:inspectionId" element={<ImageWorkspacePage />} />
              <Route path="/processing" element={<ProcessingLabPage />} />
              <Route path="/features" element={<FeatureExplorerPage />} />
              <Route path="/datasets" element={<DatasetsPage />} />
              <Route path="/ml" element={<ModelLabPage />} />
              <Route path="/experiments" element={<ExperimentsPage />} />
              <Route path="/evaluation" element={<EvaluationPage />} />
              <Route path="/anomaly" element={<AnomalyPage />} />
              <Route path="/explainability" element={<ExplainabilityPage />} />
              <Route path="/comparisons" element={<ComparisonPage />} />
              <Route path="/assistant" element={<AssistantPage />} />
              <Route path="/reports" element={<ReportsPage />} />
              <Route path="/profile" element={<ProfilePage />} />
              <Route path="/settings" element={<SettingsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
