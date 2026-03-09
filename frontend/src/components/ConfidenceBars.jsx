const confidenceStyle = (c) => {
  if (c >= 0.8) return { bar: "bg-green-500",  text: "text-green-400",  label: "High"   };
  if (c >= 0.6) return { bar: "bg-yellow-500", text: "text-yellow-400", label: "Medium" };
  return              { bar: "bg-red-500",    text: "text-red-400",    label: "Low"    };
};

const POSITION_COLOR = {
  GK:  "text-yellow-400",
  DEF: "text-blue-400",
  MID: "text-green-400",
  FWD: "text-red-400",
};

export default function ConfidenceBars({ players = [] }) {
  if (!players.length) {
    return (
      <p className="text-gray-600 text-sm text-center py-6">No player data to display.</p>
    );
  }

  const sorted = [...players].sort((a, b) => b.confidence - a.confidence);

  return (
    <div className="space-y-3">
      {sorted.map((p, i) => {
        const style = confidenceStyle(p.confidence);
        const pct = Math.round(p.confidence * 100);

        return (
          <div key={p.player_id ?? `${p.name}-${i}`} className="flex items-center gap-3">
            {/* Name */}
            <div className="w-32 shrink-0">
              <p className="text-white text-sm font-medium truncate">{p.name}</p>
              {p.position && (
                <p className={`text-xs ${POSITION_COLOR[p.position] ?? "text-gray-400"}`}>
                  {p.position}
                </p>
              )}
            </div>

            {/* Bar */}
            <div className="flex-1">
              <div className="w-full bg-gray-700 rounded-full h-2">
                <div
                  className={`h-2 rounded-full transition-all duration-500 ${style.bar}`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>

            {/* Score */}
            <div className="w-20 shrink-0 flex items-center justify-end gap-2">
              <span className={`text-xs font-semibold ${style.text}`}>{style.label}</span>
              <span className="text-gray-400 text-xs font-mono">{pct}%</span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
