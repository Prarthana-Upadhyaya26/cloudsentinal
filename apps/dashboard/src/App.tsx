import { Link, Route, Routes } from "react-router-dom";
import Compare from "./pages/Compare";
import History from "./pages/History";
import Overview from "./pages/Overview";
import ScanDetail from "./pages/ScanDetail";
import TestHistory from "./pages/TestHistory";
import TestStability from "./pages/TestStability";

export default function App() {
  return (
    <>
      <header className="top">
        <Link to="/" className="brand">CloudSentinel</Link>
        <span className="muted">Is this build safe to deploy?</span>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/repos/:repoId" element={<History />} />
          <Route path="/repos/:repoId/test-stability" element={<TestStability />} />
          <Route path="/repos/:repoId/test-history" element={<TestHistory />} />
          <Route path="/scans/:scanId" element={<ScanDetail />} />
          <Route path="/compare/:base/:head" element={<Compare />} />
          <Route path="*" element={<p>Page not found.</p>} />
        </Routes>
      </main>
    </>
  );
}
