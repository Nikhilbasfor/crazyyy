import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { MotionConfig } from "framer-motion";
import { Toaster } from "sonner";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { AdminLayout } from "./pages/AdminLayout";
import { OverviewPage } from "./pages/admin/OverviewPage";
import { ClientsPage } from "./pages/admin/ClientsPage";
import { OutboundPage } from "./pages/admin/OutboundPage";
import { VoiceStudioPage } from "./pages/admin/VoiceStudioPage";
import { SettingsPage } from "./pages/admin/SettingsPage";
import { PortalPage } from "./pages/PortalPage";

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <Toaster
        theme="dark"
        position="bottom-right"
        toastOptions={{
          style: {
            background: "#141417",
            border: "1px solid rgba(255,255,255,0.1)",
            color: "#FAFAFA",
            fontSize: "12px",
          },
        }}
      />
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/portal/:slug" element={<PortalPage />} />

          <Route path="/admin" element={<AdminLayout />}>
            <Route index element={<OverviewPage />} />
            <Route path="clients" element={<ClientsPage />} />
            <Route path="outbound" element={<OutboundPage />} />
            <Route path="voice" element={<VoiceStudioPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </MotionConfig>
  );
}
