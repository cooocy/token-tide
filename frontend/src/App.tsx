import { Navigate, Route, Routes } from 'react-router-dom';
import DashboardPage from '@/pages/DashboardPage';
import ProviderHistoryPage from '@/pages/ProviderHistoryPage';
import TokenUsagePage from '@/pages/TokenUsagePage';

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/usage" replace />} />
      <Route path="/usage" element={<TokenUsagePage />} />
      <Route path="/balances" element={<DashboardPage />} />
      <Route path="/providers/:provider/history" element={<ProviderHistoryPage />} />
      <Route path="*" element={<Navigate to="/usage" replace />} />
    </Routes>
  );
}
