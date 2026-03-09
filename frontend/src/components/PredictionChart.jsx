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

const POSITION_COLOR = {
  GK:  "#eab308",
  DEF: "#3b82f6",
  MID: "#22c55e",
  FWD: "#ef4444",
};

function CustomTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm shadow-xl">
      <p className="text-white font-semibold">{p.name}</p>
      <p className="text-gray-400 text-xs">{p.position}</p>
      <p className="text-green-400 font-bold mt-1">{Number(p.predicted_points).toFixed(1)} pts</p>
    </div>
  );
}

export default function PredictionChart({ players = [] }) {
  if (!players.length) {
    return (
      <div className="flex items-center justify-center h-48 text-gray-600 text-sm">
        No player data to display.
      </div>
    );
  }

  const data = [...players]
    .sort((a, b) => b.predicted_points - a.predicted_points)
    .map((p) => ({
      ...p,
      name: p.name.split(" ").slice(-1)[0],
      predicted_points: Number(p.predicted_points),
    }));

  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 40 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" vertical={false} />
        <XAxis
          dataKey="name"
          tick={{ fill: "#9ca3af", fontSize: 11 }}
          tickLine={false}
          axisLine={false}
          angle={-40}
          textAnchor="end"
          interval={0}
        />
        <YAxis
          tick={{ fill: "#9ca3af", fontSize: 11 }}
          tickLine={false}
          axisLine={false}
        />
        <Tooltip content={<CustomTooltip />} cursor={{ fill: "rgba(255,255,255,0.04)" }} />
        <Bar dataKey="predicted_points" radius={[4, 4, 0, 0]} maxBarSize={40}>
          {data.map((p, i) => (
            <Cell key={i} fill={POSITION_COLOR[p.position] ?? "#22c55e"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
