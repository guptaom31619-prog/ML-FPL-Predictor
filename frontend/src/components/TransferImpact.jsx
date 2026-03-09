import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";

function CustomTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm shadow-xl">
      <p className="text-white font-semibold">{p.label}</p>
      <p className="text-xs text-gray-400 mb-1">{p.role}</p>
      <p className={`font-bold ${p.isIn ? "text-green-400" : "text-red-400"}`}>
        {Number(p.points).toFixed(1)} pts
      </p>
    </div>
  );
}

export default function TransferImpact({ transfer }) {
  if (!transfer || transfer.error) {
    return (
      <p className="text-gray-600 text-sm text-center py-6">No transfer data available.</p>
    );
  }

  // Normalise both API shape and simple { player_out, out_points, player_in, in_points }
  const outName = transfer.transfer_out ?? transfer.player_out ?? "Out";
  const inName  = transfer.transfer_in  ?? transfer.player_in  ?? "In";
  const outPts  = Number(transfer.transfer_out_points ?? transfer.out_points ?? 0);
  const inPts   = Number(transfer.transfer_in_points  ?? transfer.in_points  ?? 0);
  const gain    = Number(transfer.predicted_gain ?? (inPts - outPts));

  const data = [
    { label: outName, role: "Transfer Out", points: outPts, isIn: false },
    { label: inName,  role: "Transfer In",  points: inPts,  isIn: true  },
  ];

  const maxPts = Math.max(outPts, inPts, 1);

  return (
    <div className="space-y-4">
      {/* Bar chart */}
      <ResponsiveContainer width="100%" height={180}>
        <BarChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" vertical={false} />
          <XAxis
            dataKey="label"
            tick={{ fill: "#9ca3af", fontSize: 12 }}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            domain={[0, Math.ceil(maxPts * 1.2)]}
            tick={{ fill: "#9ca3af", fontSize: 11 }}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip content={<CustomTooltip />} cursor={{ fill: "rgba(255,255,255,0.04)" }} />
          <Bar dataKey="points" radius={[4, 4, 0, 0]} maxBarSize={60}>
            {data.map((d, i) => (
              <Cell key={i} fill={d.isIn ? "#22c55e" : "#ef4444"} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>

      {/* Stat rows */}
      <div className="grid grid-cols-2 gap-3">
        <div className="bg-red-900/20 border border-red-800/40 rounded-lg p-3 text-center">
          <p className="text-xs text-gray-500 mb-1">Transfer Out</p>
          <p className="text-white font-semibold text-sm truncate">{outName}</p>
          {transfer.transfer_out_price != null && (
            <p className="text-red-400 font-bold">£{Number(transfer.transfer_out_price).toFixed(1)}m</p>
          )}
          <p className="text-gray-400 text-xs mt-1">{outPts.toFixed(1)} pts</p>
        </div>
        <div className="bg-green-900/20 border border-green-800/40 rounded-lg p-3 text-center">
          <p className="text-xs text-gray-500 mb-1">Transfer In</p>
          <p className="text-white font-semibold text-sm truncate">{inName}</p>
          {transfer.transfer_in_price != null && (
            <p className="text-green-400 font-bold">£{Number(transfer.transfer_in_price).toFixed(1)}m</p>
          )}
          <p className="text-gray-400 text-xs mt-1">{inPts.toFixed(1)} pts</p>
        </div>
      </div>

      {/* Gain banner */}
      <div className={`rounded-lg px-4 py-3 flex items-center justify-between ${
        gain > 0 ? "bg-green-900/30 border border-green-700/40" : "bg-gray-800 border border-gray-700"
      }`}>
        <span className="text-sm text-gray-300">Expected gain</span>
        <span className={`text-lg font-bold ${gain > 0 ? "text-green-400" : "text-gray-400"}`}>
          {gain > 0 ? "+" : ""}{gain.toFixed(1)} pts
        </span>
      </div>
    </div>
  );
}
