import { Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { ComingSoon } from "./pages/ComingSoon";
import { Dashboard } from "./pages/Dashboard";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="generate" element={<ComingSoon title="Generate Notes" milestone="Milestone 2" />} />
        <Route path="library" element={<ComingSoon title="My Library" milestone="Milestone 6" />} />
        <Route path="queue" element={<ComingSoon title="Processing Queue" milestone="Milestone 7" />} />
        <Route path="settings" element={<ComingSoon title="Settings" milestone="Milestone 6" />} />
        <Route path="about" element={<ComingSoon title="About" milestone="Milestone 8" />} />
      </Route>
    </Routes>
  );
}
