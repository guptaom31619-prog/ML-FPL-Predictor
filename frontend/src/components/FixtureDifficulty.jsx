const FDR_STYLE = {
  1: { bg: "bg-[#375523]", text: "text-white",    bar: "bg-[#375523]", label: "Very Easy" },
  2: { bg: "bg-[#01fc7a]", text: "text-[#01fc7a]", bar: "bg-[#01fc7a]", label: "Easy" },
  3: { bg: "bg-[#e7e7e7]", text: "text-gray-300",  bar: "bg-gray-400",  label: "Medium" },
  4: { bg: "bg-[#ff1751]", text: "text-[#ff1751]", bar: "bg-[#ff1751]", label: "Hard" },
  5: { bg: "bg-[#861d46]", text: "text-[#c94a7a]", bar: "bg-[#861d46]", label: "Very Hard" },
};

const FDR_BADGE = {
  1: "bg-[#375523] text-white",
  2: "bg-[#01fc7a] text-gray-900",
  3: "bg-[#e7e7e7] text-gray-900",
  4: "bg-[#ff1751] text-white",
  5: "bg-[#861d46] text-white",
};

const POS_CLR = { GK: "text-yellow-400", DEF: "text-blue-400", MID: "text-green-400", FWD: "text-red-400" };

export default function FixtureDifficulty({ players = [] }) {
  if (!players.length) return <p className="text-gray-600 text-sm text-center py-6">No player data.</p>;

  const sorted = [...players].sort((a, b) => (a.fixture_difficulty || 3) - (b.fixture_difficulty || 3));

  return (
    <div className="space-y-1.5">
      {sorted.map((p, i) => {
        const d = Math.round(Number(p.fixture_difficulty) || 3);
        const fdr = Math.min(5, Math.max(1, d));
        const s = FDR_STYLE[fdr];
        const games = Number(p.games_in_next_gw) || 1;
        const isHome = Number(p.is_home) === 1;

        return (
          <div key={p.player_id ?? `${p.name}-${i}`} className="flex items-center gap-3 bg-gray-800/50 rounded-lg px-3 py-2.5">
            <div className="w-28 shrink-0">
              <p className="text-white text-sm font-medium truncate">{p.name}</p>
              <p className={`text-[11px] ${POS_CLR[p.position]}`}>{p.position}</p>
            </div>

            <div className="flex-1 flex items-center gap-2">
              <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${FDR_BADGE[fdr]}`}>
                FDR {fdr}
              </span>
              <span className={`text-xs font-semibold ${s.text}`}>{s.label}</span>
              {isHome !== undefined && (
                <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${isHome ? "bg-green-500/15 text-green-400" : "bg-gray-700 text-gray-400"}`}>
                  {isHome ? "HOME" : "AWAY"}
                </span>
              )}
            </div>

            <div className="shrink-0">
              <span className={`inline-block text-[11px] font-bold px-2 py-1 rounded-full ${
                games >= 2 ? "bg-green-500/20 text-green-400" : games === 0 ? "bg-red-500/20 text-red-400" : "bg-gray-700 text-gray-300"
              }`}>
                {games === 0 ? "BGW" : games >= 2 ? `${games}× DGW` : "1 game"}
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
