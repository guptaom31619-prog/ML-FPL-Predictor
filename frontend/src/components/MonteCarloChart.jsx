import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
  ReferenceLine,
} from "recharts";

function CustomTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const { range, probability, pct } = payload[0].payload;
  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm shadow-xl">
      <p className="text-white font-semibold">{range} pts</p>
      <p className="text-green-400 font-bold">{pct}%</p>
      <p className="text-gray-500 text-xs">probability: {probability.toFixed(4)}</p>
    </div>
  );
}

export default function MonteCarloChart({ distribution = {} }) {
  const entries = Object.entries(distribution);

  if (!entries.length) {
    return (
      <div className="flex items-center justify-center h-48 text-gray-600 text-sm">
        No distribution data available.
      </div>
    );
  }

  const data = entries
    .filter(([, prob]) => prob > 0)
    .map(([range, probability]) => ({
      range,
      probability,
      pct: (probability * 100).toFixed(1),
    }));

  const peak = data.reduce((a, b) => (b.probability > a.probability ? b : a), data[0]);

  return (
    <div className="space-y-3">
      {/* Summary chips */}
      <div className="flex flex-wrap gap-2">
        <span className="text-xs px-2 py-1 rounded-full bg-green-500/20 text-green-400">
          Most likely: <strong>{peak.range} pts</strong> ({peak.pct}%)
        </span>
      </div>

      <ResponsiveContainer width="100%" height={220}>
        <BarChart data={data} margin={{ top: 8, right: 12, left: -8, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" vertical={false} />
          <XAxis
            dataKey="range"
            tick={{ fill: "#9ca3af", fontSize: 11 }}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
            tick={{ fill: "#9ca3af", fontSize: 11 }}
            tickLine={false}
            axisLine={false}
            domain={[0, "auto"]}
          />
          <Tooltip content={<CustomTooltip />} cursor={{ fill: "rgba(255,255,255,0.04)" }} />
          <ReferenceLine
            y={peak.probability}
            stroke="#22c55e"
            strokeDasharray="4 3"
            strokeOpacity={0.4}
          />
          <Bar dataKey="probability" radius={[4, 4, 0, 0]} maxBarSize={56}>
            {data.map((d, i) => (
              <Cell
                key={i}
                fill={d.range === peak.range ? "#22c55e" : "#334155"}
                fillOpacity={d.range === peak.range ? 1 : 0.8}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
