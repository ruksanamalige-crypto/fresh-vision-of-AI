import { useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import SidebarLayout from "./components/SidebarLayout";
import DashboardPage from "./pages/DashboardPage";
import HistoryPage from "./pages/HistoryPage";
import ResultPage from "./pages/ResultPage";
import AboutPage from "./pages/AboutPage";

export default function App() {
  const [modelReady, setModelReady] = useState(false);

  return (
    <BrowserRouter>
      <SidebarLayout modelReady={modelReady}>
        <Routes>
          <Route
            path="/"
            element={<DashboardPage onModelReadyChange={setModelReady} />}
          />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/results/:inspectionId" element={<ResultPage />} />
          <Route path="/inspection/:inspectionId" element={<ResultPage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </SidebarLayout>
    </BrowserRouter>
  );
}
