const FEATURES = [
  {
    icon: "⚽",
    title: "820+ Live Players",
    desc: "Real-time data from the official FPL API. Auto-refreshes every 10 minutes.",
    color: "from-green-500/20 to-green-500/5 border-green-500/20",
  },
  {
    icon: "🧠",
    title: "XGBoost Predictions",
    desc: "Trained on form, fixtures, availability, and ICT data to forecast gameweek points.",
    color: "from-blue-500/20 to-blue-500/5 border-blue-500/20",
  },
  {
    icon: "📊",
    title: "Monte Carlo Simulation",
    desc: "1,000-run score distribution with captain haul probability and risk analysis.",
    color: "from-purple-500/20 to-purple-500/5 border-purple-500/20",
  },
  {
    icon: "👑",
    title: "Captain Rankings",
    desc: "AI-ranked captains by fixture-adjusted expected points with confidence scores.",
    color: "from-yellow-500/20 to-yellow-500/5 border-yellow-500/20",
  },
  {
    icon: "🔄",
    title: "Transfer Engine",
    desc: "Scans every possible swap to find the highest-gain transfer within your budget.",
    color: "from-red-500/20 to-red-500/5 border-red-500/20",
  },
  {
    icon: "🏟️",
    title: "Fixture Difficulty",
    desc: "Next 5 fixtures per team with difficulty ratings, DGW detection, and home/away context.",
    color: "from-cyan-500/20 to-cyan-500/5 border-cyan-500/20",
  },
];

export default function Home({ onNavigate }) {
  return (
    <div className="w-full">
      {/* ── Hero ── */}
      <section className="relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-b from-green-500/5 via-transparent to-transparent pointer-events-none" />
        <div className="max-w-5xl mx-auto px-4 pt-20 pb-24 text-center relative z-10">
          <div className="inline-flex items-center gap-2 bg-green-500/10 border border-green-500/20 rounded-full px-4 py-1.5 mb-6">
            <span className="w-2 h-2 rounded-full bg-green-400 animate-pulse" />
            <span className="text-green-400 text-xs font-semibold tracking-wide uppercase">
              Live Data · GW Active
            </span>
          </div>

          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold text-white leading-[1.1] mb-6 tracking-tight">
            Outsmart every manager<br />
            <span className="bg-gradient-to-r from-green-400 to-emerald-400 bg-clip-text text-transparent">
              with AI predictions
            </span>
          </h1>

          <p className="text-gray-400 text-base sm:text-lg max-w-2xl mx-auto mb-10 leading-relaxed">
            Build your squad, get fixture-adjusted point predictions, captain rankings,
            transfer suggestions, and chip timing — all in one dashboard.
          </p>

          <div className="flex flex-wrap justify-center gap-3">
            <button
              onClick={() => onNavigate("team-builder")}
              className="bg-green-500 hover:bg-green-400 text-gray-950 font-bold px-8 py-3 rounded-xl text-sm transition-all shadow-lg shadow-green-500/20 hover:shadow-green-500/30"
            >
              Build Your Squad
            </button>
            <button
              onClick={() => onNavigate("analysis")}
              className="border border-gray-700 text-gray-300 hover:text-white hover:border-gray-500 font-medium px-8 py-3 rounded-xl text-sm transition-all"
            >
              View Analysis
            </button>
          </div>
        </div>
      </section>

      {/* ── How it works ── */}
      <section className="max-w-4xl mx-auto px-4 pb-20">
        <div className="grid grid-cols-3 gap-px bg-gray-800/50 rounded-2xl overflow-hidden border border-gray-800">
          {[
            { num: "01", label: "Build Squad", desc: "Pick 15 players within £100m" },
            { num: "02", label: "Run AI Engine", desc: "One-click full GW strategy" },
            { num: "03", label: "Dominate", desc: "Pitch view, charts, insights" },
          ].map(({ num, label, desc }) => (
            <div key={num} className="bg-gray-900/80 p-6 text-center">
              <span className="text-green-400 font-mono text-xs font-bold">{num}</span>
              <h3 className="text-white font-bold mt-2 mb-1">{label}</h3>
              <p className="text-gray-500 text-sm">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ── Features ── */}
      <section className="max-w-6xl mx-auto px-4 pb-24">
        <div className="text-center mb-12">
          <h2 className="text-2xl sm:text-3xl font-bold text-white mb-3">
            Everything you need to win
          </h2>
          <p className="text-gray-500 text-sm max-w-lg mx-auto">
            ML models, live data, Monte Carlo sims, and strategic recommendations — all working together.
          </p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {FEATURES.map(({ icon, title, desc, color }) => (
            <div
              key={title}
              className={`bg-gradient-to-br ${color} border rounded-xl p-5 hover:scale-[1.02] transition-transform duration-200`}
            >
              <div className="text-2xl mb-3">{icon}</div>
              <h3 className="text-white font-bold mb-1.5">{title}</h3>
              <p className="text-gray-400 text-sm leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
