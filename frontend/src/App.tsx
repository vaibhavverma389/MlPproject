import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "@/hooks/useAuth";
import { ThemeProvider } from "@/hooks/useTheme";
import { ProtectedRoute } from "@/components/common/ProtectedRoute";
import { AppShell } from "@/components/layout/AppShell";
import { LandingPage } from "@/pages/LandingPage";
import { LoginPage } from "@/pages/LoginPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { DashboardOverviewPage } from "@/pages/DashboardOverviewPage";
import { ResumeUploadPage } from "@/pages/ResumeUploadPage";
import { ResumeAnalysisPage } from "@/pages/ResumeAnalysisPage";
import { JobManagerPage } from "@/pages/JobManagerPage";
import { JobMatchingResultsPage } from "@/pages/JobMatchingResultsPage";
import { SkillGapAnalysisPage } from "@/pages/SkillGapAnalysisPage";
import { AnalysisHistoryPage } from "@/pages/AnalysisHistoryPage";
import { ModelPerformancePage } from "@/pages/ModelPerformancePage";
import { ProfilePage } from "@/pages/ProfilePage";
import { SettingsPage } from "@/pages/SettingsPage";

function ProtectedLayout({ children }: { children: React.ReactNode }) {
  return (
    <ProtectedRoute>
      <AppShell>{children}</AppShell>
    </ProtectedRoute>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            <Route path="/dashboard" element={<ProtectedLayout><DashboardOverviewPage /></ProtectedLayout>} />
            <Route path="/resumes" element={<ProtectedLayout><ResumeUploadPage /></ProtectedLayout>} />
            <Route path="/analyze" element={<ProtectedLayout><ResumeAnalysisPage /></ProtectedLayout>} />
            <Route path="/analyze/:id" element={<ProtectedLayout><ResumeAnalysisPage /></ProtectedLayout>} />
            <Route path="/jobs" element={<ProtectedLayout><JobManagerPage /></ProtectedLayout>} />
            <Route path="/batch-match" element={<ProtectedLayout><JobMatchingResultsPage /></ProtectedLayout>} />
            <Route path="/skill-gaps" element={<ProtectedLayout><SkillGapAnalysisPage /></ProtectedLayout>} />
            <Route path="/history" element={<ProtectedLayout><AnalysisHistoryPage /></ProtectedLayout>} />
            <Route path="/model-performance" element={<ProtectedLayout><ModelPerformancePage /></ProtectedLayout>} />
            <Route path="/profile" element={<ProtectedLayout><ProfilePage /></ProtectedLayout>} />
            <Route path="/settings" element={<ProtectedLayout><SettingsPage /></ProtectedLayout>} />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
