import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";

function CustomTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm shadow-xl">
      <p className="text-white font-semibold">{p.name}</p>
      <p className="text-gray-400 text-xs">{p.position} · {p.games_in_next_gw} game{p.games_in_next_gw !== 1 ? "s" : ""} · Diff {p.fixture_difficulty}</p>
      <p className="text-green-400 font-bold mt-1">{Number(p.adjusted_points).toFixed(1)} adj pts</p>
    </div>
  );
}

export default function CaptainChart({ captains = [] }) {
  if (!captains.length) {
    return (
      <div className="flex items-center justify-center h-48 text-gray-600 text-sm">
        No captain data to display.
      </div>
    );
  }

  const data = [...captains]
    .map((p) => ({
      ...p,
      // normalise both { player, points } and { name, adjusted_points } shapes
      name:           p.name   ?? p.player ?? "Unknown",
      adjusted_points: Number(p.adjusted_points ?? p.points ?? 0),
    }))
    .sort((a, b) => b.adjusted_points - a.adjusted_points);

  const maxPts = data[0]?.adjusted_points;

  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 8 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" vertical={false} />
        <XAxis
          dataKey="name"
          tick={{ fill: "#9ca3af", fontSize: 11 }}
          tickLine={false}
          axisLine={false}
        />
        <YAxis
          tick={{ fill: "#9ca3af", fontSize: 11 }}
          tickLine={false}
          axisLine={false}
        />
        <Tooltip content={<CustomTooltip />} cursor={{ fill: "rgba(255,255,255,0.04)" }} />
        <Bar dataKey="adjusted_points" radius={[4, 4, 0, 0]} maxBarSize={48}>
          {data.map((p, i) => (
            <Cell
              key={i}
              fill={p.adjusted_points === maxPts ? "#22c55e" : "#374151"}
            />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
