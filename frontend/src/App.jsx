import { useState } from "react";
import Home from "./pages/Home";
import TeamBuilder from "./pages/TeamBuilder";
import Analysis from "./pages/Analysis";

const NAV_ITEMS = [
  { id: "home", label: "Home" },
  { id: "team-builder", label: "Team Builder" },
  { id: "analysis", label: "AI Analysis" },
];

export default function App() {
  const [activePage, setActivePage] = useState("home");
  const [analysisResult, setAnalysisResult] = useState(null);

  const navigateTo = (page, result = null) => {
    if (result !== null) setAnalysisResult(result);
    setActivePage(page);
  };

  const renderPage = () => {
    switch (activePage) {
      case "home":         return <Home onNavigate={setActivePage} />;
      case "team-builder": return <TeamBuilder onAnalysisReady={(r) => navigateTo("analysis", r)} />;
      case "analysis":     return <Analysis result={analysisResult} />;
      default:             return <Home onNavigate={setActivePage} />;
    }
  };

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100">
      {/* ── Navbar ── */}
      <nav className="sticky top-0 z-50 border-b border-white/5 bg-gray-950/80 backdrop-blur-xl">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between">
          <div
            className="flex items-center gap-2.5 cursor-pointer"
            onClick={() => setActivePage("home")}
          >
            <div className="w-8 h-8 rounded-lg bg-green-500 flex items-center justify-center text-gray-950 font-extrabold text-xs tracking-tight">
              FPL
            </div>
            <span className="text-base font-bold text-white hidden sm:block">
              FPL AI Predictor
            </span>
          </div>

          <div className="flex items-center gap-1 bg-gray-900/60 rounded-lg p-1">
            {NAV_ITEMS.map(({ id, label }) => (
              <button
                key={id}
                onClick={() => setActivePage(id)}
                className={`px-3.5 py-1.5 rounded-md text-sm font-medium transition-all duration-200 ${
                  activePage === id
                    ? "bg-green-500 text-gray-950 shadow-sm shadow-green-500/25"
                    : "text-gray-400 hover:text-white"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      </nav>

      {/* ── Page content ── */}
      <main className="w-full">{renderPage()}</main>
    </div>
  );
}
