import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { SecurityDataProvider } from "./context/SecurityDataContext";
import { Layout } from "./components/Layout";
import { OverviewPage } from "./pages/OverviewPage";
import { TransactionsPage } from "./pages/TransactionsPage";
import { SubscriptionsPage } from "./pages/SubscriptionsPage";
import { SuspiciousPage } from "./pages/SuspiciousPage";
import { PriceChangesPage } from "./pages/PriceChangesPage";
import { EssentialsPage } from "./pages/EssentialsPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SettingsPage } from "./pages/SettingsPage";

export default function App() {
  return (
    <BrowserRouter>
      <SecurityDataProvider>
        <Layout>
          <Routes>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/transactions" element={<TransactionsPage />} />
            <Route path="/subscriptions" element={<SubscriptionsPage />} />
            <Route path="/suspicious" element={<SuspiciousPage />} />
            <Route path="/price-changes" element={<PriceChangesPage />} />
            <Route path="/essentials" element={<EssentialsPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </SecurityDataProvider>
    </BrowserRouter>
  );
}
