import Pitch from "../components/Pitch";
import PredictionChart from "../components/PredictionChart";
import CaptainChart from "../components/CaptainChart";
import FixtureDifficulty from "../components/FixtureDifficulty";
import TransferImpact from "../components/TransferImpact";
import MonteCarloChart from "../components/MonteCarloChart";
import ConfidenceBars from "../components/ConfidenceBars";

const POS_CLR = { GK: "text-yellow-400", DEF: "text-blue-400", MID: "text-green-400", FWD: "text-red-400" };

function Card({ title, children, span = 1 }) {
  return (
    <div className={`bg-gray-900/50 border border-white/5 rounded-xl overflow-hidden ${span === 2 ? "lg:col-span-2" : ""}`}>
      {title && (
        <div className="px-5 py-3 border-b border-white/5">
          <h4 className="text-xs font-semibold text-gray-400 uppercase tracking-wider">{title}</h4>
        </div>
      )}
      <div className="p-5">{children}</div>
    </div>
  );
}

function Stat({ label, value, sub }) {
  return (
    <div className="bg-gray-800/40 rounded-lg p-4 text-center">
      <p className="text-[11px] text-gray-500 uppercase tracking-wider mb-1">{label}</p>
      <p className="text-xl font-bold text-white tabular-nums">{value}</p>
      {sub && <p className="text-[11px] text-gray-500 mt-0.5">{sub}</p>}
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center min-h-[65vh] text-center px-4">
      <div className="w-16 h-16 rounded-2xl bg-gray-800/80 border border-white/5 flex items-center justify-center text-3xl mb-5">
        🤖
      </div>
      <h2 className="text-xl font-bold text-white mb-2">No Analysis Yet</h2>
      <p className="text-gray-500 text-sm max-w-sm">
        Go to <span className="text-green-400 font-medium">Team Builder</span>, pick your
        15-player squad, then click <span className="text-green-400 font-medium">Run AI Analysis</span>.
      </p>
    </div>
  );
}

export default function Analysis({ result }) {
  if (!result) return <EmptyState />;

  const {
    team_projection, top_captains, bench_order,
    transfer_plan, chip_recommendation, explanations,
    player_predictions, team_score_distribution,
    captain_risk_profile, vice_captain_risk_profile,
    wildcard_squad,
  } = result;

  const startingXI = (player_predictions ?? []).filter((p) => p.role === "starting");
  const captain = top_captains?.[0];
  const viceCaptain = top_captains?.[1];
  const transfer = transfer_plan;
  const chip = chip_recommendation;
  const wcSquad = wildcard_squad?.squad ?? [];
  const wcXI = wcSquad.filter((p) => p.role === "starting");
  const wcBench = wcSquad.filter((p) => p.role === "bench");
  const wcCaptain = wildcard_squad?.captain;
  const wcViceCaptain = wildcard_squad?.vice_captain;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      {/* ── Header ── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">AI Analysis</h2>
          <p className="text-gray-500 text-sm mt-0.5">
            GW{team_projection?.gameweek} · {explanations?.[0]}
          </p>
        </div>
        {chip?.recommended_chip && (
          <div className="inline-flex items-center gap-2 bg-purple-500/10 border border-purple-500/20 rounded-xl px-4 py-2">
            <span className="text-lg">
              {chip.recommended_chip === "triple_captain" ? "3×" :
               chip.recommended_chip === "bench_boost"    ? "📈" :
               chip.recommended_chip === "free_hit"       ? "🔄" : "🃏"}
            </span>
            <span className="text-purple-300 text-sm font-semibold capitalize">
              {chip.recommended_chip.replace(/_/g, " ")}
            </span>
          </div>
        )}
      </div>

      {/* ── Stats Row ── */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <Stat label="Gameweek" value={`GW${team_projection?.gameweek}`} />
        <Stat label="Projected Points" value={`${team_projection?.xi_adjusted_points}`} sub="adjusted" />
        <Stat label="Free Transfers" value={team_projection?.free_transfers} />
        <Stat label="In the Bank" value={`£${team_projection?.bank?.toFixed(1)}m`} />
      </div>

      {/* ── Pitch + Predicted Points ── */}
      {startingXI.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Card title="Starting XI">
            <Pitch squad={startingXI} readonly />
          </Card>
          <Card title="Predicted Points — Starting XI">
            <div className="flex gap-3 mb-3 text-[11px] text-gray-500">
              {[["GK","#eab308"],["DEF","#3b82f6"],["MID","#22c55e"],["FWD","#ef4444"]].map(([pos, c]) => (
                <span key={pos} className="flex items-center gap-1">
                  <span className="w-2 h-2 rounded-sm" style={{ background: c }} />
                  {pos}
                </span>
              ))}
            </div>
            <PredictionChart players={startingXI} />
          </Card>
        </div>
      )}

      {/* ── Monte Carlo + Captain Risk ── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {team_score_distribution?.distribution && (
          <Card title="Monte Carlo Distribution">
            <MonteCarloChart distribution={team_score_distribution.distribution} />
            <div className="grid grid-cols-3 gap-2 mt-4 pt-3 border-t border-white/5">
              {[
                ["Expected", `${team_score_distribution.expected_points} pts`, "text-green-400"],
                ["Median",   `${team_score_distribution.median_points} pts`,   "text-white"],
                ["Std Dev",  `±${team_score_distribution.std_dev}`,            "text-gray-400"],
              ].map(([label, value, cls]) => (
                <div key={label} className="text-center">
                  <p className="text-[11px] text-gray-500 mb-0.5">{label}</p>
                  <p className={`font-bold text-sm ${cls}`}>{value}</p>
                </div>
              ))}
            </div>
          </Card>
        )}

        {(captain_risk_profile || vice_captain_risk_profile) && (
          <Card title="Captain & Vice-Captain">
            <div className="space-y-5">
              {[
                { profile: captain_risk_profile, badge: "C", label: "Captain", accent: "green" },
                { profile: vice_captain_risk_profile, badge: "VC", label: "Vice-Captain", accent: "blue" },
              ].map(({ profile, badge, label, accent }) => {
                if (!profile) return null;
                const accentMap = {
                  green: { ring: "bg-green-500/15 border-green-500/30 text-green-400", bar: "bg-green-500", haul: "text-green-400", blank: "text-green-400" },
                  blue:  { ring: "bg-blue-500/15 border-blue-500/30 text-blue-400",   bar: "bg-blue-500",  haul: "text-blue-400",  blank: "text-blue-400" },
                };
                const a = accentMap[accent];
                return (
                  <div key={badge}>
                    <div className="flex items-center gap-3 mb-3">
                      <div className={`w-10 h-10 rounded-full border flex items-center justify-center font-black text-sm ${a.ring}`}>
                        {badge}
                      </div>
                      <div className="flex-1">
                        <p className="text-white font-bold text-sm">{profile.name}</p>
                        <p className="text-gray-500 text-xs">{label} · {profile.expected_points} expected pts</p>
                      </div>
                    </div>
                    <div className="grid grid-cols-2 gap-2 mb-2">
                      <div className="bg-gray-800/40 rounded-lg p-2.5 text-center">
                        <p className="text-[10px] text-gray-500 mb-0.5">Haul (≥10)</p>
                        <p className={`font-bold text-sm ${profile.probability_haul > 0.7 ? a.haul : "text-yellow-400"}`}>
                          {(profile.probability_haul * 100).toFixed(1)}%
                        </p>
                      </div>
                      <div className="bg-gray-800/40 rounded-lg p-2.5 text-center">
                        <p className="text-[10px] text-gray-500 mb-0.5">Blank (≤2)</p>
                        <p className={`font-bold text-sm ${profile.probability_blank < 0.05 ? a.blank : "text-red-400"}`}>
                          {(profile.probability_blank * 100).toFixed(1)}%
                        </p>
                      </div>
                    </div>
                    <div>
                      <div className="w-full bg-gray-800 rounded-full h-1.5">
                        <div className={`h-1.5 rounded-full ${a.bar} transition-all duration-700`} style={{ width: `${profile.probability_haul * 100}%` }} />
                      </div>
                    </div>
                    {badge === "C" && vice_captain_risk_profile && (
                      <div className="border-b border-white/5 mt-4" />
                    )}
                  </div>
                );
              })}
            </div>
          </Card>
        )}
      </div>

      {/* ── Captain + Transfer ── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card title="Captain Rankings">
          <CaptainChart captains={top_captains ?? []} />
          <div className="mt-4 pt-3 border-t border-white/5 space-y-3">
            {[
              { p: captain, badge: "C", cls: "bg-green-500/15 border-green-500/30 text-green-400" },
              { p: viceCaptain, badge: "VC", cls: "bg-blue-500/15 border-blue-500/30 text-blue-400" },
            ].map(({ p, badge, cls }) => p && (
              <div key={badge} className="flex items-center gap-3">
                <div className={`w-9 h-9 rounded-full border flex items-center justify-center font-bold text-sm ${cls}`}>{badge}</div>
                <div>
                  <p className="text-white font-semibold text-sm">{p.name}</p>
                  <p className="text-gray-500 text-xs">
                    <span className={POS_CLR[p.position]}>{p.position}</span>
                    {" · "}{p.adjusted_points?.toFixed(1)} adj pts
                    {" · "}{p.games_in_next_gw} game{p.games_in_next_gw !== 1 ? "s" : ""}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card title="Transfer Suggestion">
          <TransferImpact transfer={transfer} />
          {transfer?.action && (
            <div className="mt-4 pt-3 border-t border-white/5">
              <div className={`rounded-lg px-3 py-2 text-sm font-bold ${
                transfer.action.decision === "MAKE_TRANSFER" ? "bg-green-500/10 text-green-400" :
                transfer.action.decision === "TAKE_HIT"      ? "bg-yellow-500/10 text-yellow-400" :
                "bg-gray-800 text-gray-400"
              }`}>
                {transfer.action.decision?.replace(/_/g, " ")}
              </div>
              <p className="text-gray-500 text-xs mt-2">{transfer.action.reason}</p>
            </div>
          )}
        </Card>
      </div>

      {/* ── Confidence + Fixture Difficulty ── */}
      {startingXI.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Card title="Prediction Confidence">
            <ConfidenceBars players={startingXI} />
          </Card>
          <Card title="Fixture Difficulty">
            <FixtureDifficulty players={player_predictions ?? []} />
          </Card>
        </div>
      )}

      {/* ── Bench + Chip ── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card title="Bench Order">
          <div className="space-y-2">
            {bench_order?.bench_order?.map((p, i) => (
              <div key={p.player_id} className="flex items-center gap-3 py-1.5 border-b border-white/[0.03] last:border-0">
                <span className="w-5 text-center text-gray-600 text-xs font-mono">{i + 1}</span>
                <div className="flex-1 flex items-center justify-between">
                  <div>
                    <span className="text-white text-sm font-medium">{p.name}</span>
                    <span className={`ml-2 text-[11px] ${POS_CLR[p.position]}`}>{p.position}</span>
                  </div>
                  <span className="text-gray-400 text-sm tabular-nums">{p.adjusted_points?.toFixed(1)}</span>
                </div>
              </div>
            ))}
          </div>
          <div className="pt-3 mt-2 border-t border-white/5 flex justify-between text-sm">
            <span className="text-gray-500">Total bench</span>
            <span className="text-white font-semibold tabular-nums">{bench_order?.total_adjusted_points?.toFixed(1)} pts</span>
          </div>
        </Card>

        <Card title="Chip Strategy">
          {chip?.recommended_chip ? (
            <div className="space-y-3">
              <div className="flex items-center gap-3">
                <div className="w-11 h-11 rounded-xl bg-purple-500/15 border border-purple-500/25 flex items-center justify-center text-xl">
                  {chip.recommended_chip === "triple_captain" ? "3×" :
                   chip.recommended_chip === "bench_boost"    ? "📈" :
                   chip.recommended_chip === "free_hit"       ? "🔄" : "🃏"}
                </div>
                <div>
                  <p className="text-white font-bold capitalize">{chip.recommended_chip.replace(/_/g, " ")}</p>
                  <p className="text-purple-400 text-xs">Recommended</p>
                </div>
              </div>
              <p className="text-gray-400 text-sm leading-relaxed">{chip.reason}</p>
            </div>
          ) : (
            <div>
              <p className="text-gray-300 font-semibold">No chip recommended</p>
              <p className="text-gray-500 text-sm mt-1">{chip?.reason}</p>
            </div>
          )}
        </Card>
      </div>

      {/* ── Wildcard / Free Hit Squad ── */}
      {wildcard_squad && wcSquad.length > 0 && (
        <div className="space-y-4">
          <div className="bg-gradient-to-r from-purple-500/10 to-pink-500/10 border border-purple-500/20 rounded-xl p-5">
            <div className="flex items-center gap-3 mb-1">
              <span className="text-2xl">{chip?.recommended_chip === "free_hit" ? "🔄" : "🃏"}</span>
              <div>
                <h3 className="text-lg font-bold text-white capitalize">
                  {chip?.recommended_chip?.replace(/_/g, " ")} Squad
                </h3>
                <p className="text-gray-400 text-xs">
                  Best 15 players within £{wildcard_squad.total_cost}m
                  {wildcard_squad.remaining_budget > 0 && ` · £${wildcard_squad.remaining_budget}m remaining`}
                </p>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card title={`${chip?.recommended_chip === "free_hit" ? "Free Hit" : "Wildcard"} Starting XI (${wildcard_squad.formation})`}>
              <Pitch squad={wcXI} readonly />
            </Card>

            <Card title="Squad Breakdown">
              <div className="space-y-4">
                {/* Captain & VC */}
                <div className="space-y-2">
                  <p className="text-[10px] text-gray-500 uppercase font-semibold tracking-wider">Captain & Vice-Captain</p>
                  {[
                    { p: wcCaptain, badge: "C", cls: "bg-green-500/15 border-green-500/30 text-green-400" },
                    { p: wcViceCaptain, badge: "VC", cls: "bg-blue-500/15 border-blue-500/30 text-blue-400" },
                  ].map(({ p, badge, cls }) => p && (
                    <div key={badge} className="flex items-center gap-3">
                      <div className={`w-8 h-8 rounded-full border flex items-center justify-center font-black text-xs ${cls}`}>{badge}</div>
                      <div>
                        <span className="text-white text-sm font-semibold">{p.name}</span>
                        <span className={`ml-2 text-[11px] ${POS_CLR[p.position]}`}>{p.position}</span>
                        <span className="ml-2 text-gray-500 text-xs">{p.adjusted_points?.toFixed(1)} pts</span>
                      </div>
                    </div>
                  ))}
                </div>

                {/* Starting XI list */}
                <div>
                  <p className="text-[10px] text-gray-500 uppercase font-semibold tracking-wider mb-2">Starting XI</p>
                  <div className="space-y-1">
                    {wcXI.sort((a, b) => (b.adjusted_points || 0) - (a.adjusted_points || 0)).map((p) => (
                      <div key={p.player_id} className="flex items-center justify-between py-1.5 border-b border-white/[0.03] last:border-0">
                        <div className="flex items-center gap-2">
                          <span className={`text-[10px] font-bold w-7 ${POS_CLR[p.position]}`}>{p.position}</span>
                          <span className="text-white text-sm">{p.name}</span>
                          <span className="text-gray-600 text-[10px]">£{p.price?.toFixed(1)}m</span>
                        </div>
                        <span className="text-green-400 text-sm font-semibold tabular-nums">{p.adjusted_points?.toFixed(1)}</span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Bench */}
                <div>
                  <p className="text-[10px] text-gray-500 uppercase font-semibold tracking-wider mb-2">Bench Order</p>
                  <div className="space-y-1">
                    {(wildcard_squad.bench_order?.bench_order ?? wcBench).map((p, i) => (
                      <div key={p.player_id} className="flex items-center justify-between py-1.5 border-b border-white/[0.03] last:border-0">
                        <div className="flex items-center gap-2">
                          <span className="text-gray-600 text-xs font-mono w-4 text-center">{i + 1}</span>
                          <span className={`text-[10px] font-bold w-7 ${POS_CLR[p.position]}`}>{p.position}</span>
                          <span className="text-gray-300 text-sm">{p.name}</span>
                          <span className="text-gray-600 text-[10px]">£{p.price?.toFixed(1)}m</span>
                        </div>
                        <span className="text-gray-400 text-sm tabular-nums">{(p.adjusted_points ?? p.predicted_points)?.toFixed(1)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </Card>
          </div>
        </div>
      )}

      {/* ── Summary ── */}
      {explanations?.length > 0 && (
        <Card title="Summary">
          <ul className="space-y-2">
            {explanations.map((e, i) => (
              <li key={i} className="flex gap-2 text-sm text-gray-400">
                <span className="text-green-500 shrink-0 mt-0.5">•</span>
                <span className="leading-relaxed">{e}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
