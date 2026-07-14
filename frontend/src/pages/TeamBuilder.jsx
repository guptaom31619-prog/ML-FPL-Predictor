import { useState, useEffect, useMemo, useCallback } from "react";
import { DragDropContext, Droppable, Draggable } from "@hello-pangea/dnd";
import { getPlayers, getStatus, analyzeSquad } from "../api";
import Pitch from "../components/Pitch";

const POSITIONS = ["All", "GK", "DEF", "MID", "FWD"];
const MAX_SQUAD = 15;
const MAX_PER_CLUB = 3;
const SQUAD_LIMITS = { GK: 2, DEF: 5, MID: 5, FWD: 3 };

const ALL_CHIPS = ["wildcard", "free_hit", "bench_boost", "triple_captain"];
const CHIP_LABELS = { wildcard: "Wildcard", free_hit: "Free Hit", bench_boost: "Bench Boost", triple_captain: "Triple Captain" };

const FDR_BG = {
  1: "bg-[#375523] text-white",
  2: "bg-[#01fc7a] text-gray-900",
  3: "bg-[#e7e7e7] text-gray-900",
  4: "bg-[#ff1751] text-white",
  5: "bg-[#861d46] text-white",
};

const STATUS_ICON = {
  i: { bg: "bg-red-500",   text: "!" },
  s: { bg: "bg-red-500",   text: "S" },
  u: { bg: "bg-red-500",   text: "!" },
  d: { bg: "bg-amber-500", text: "?" },
  n: { bg: "bg-amber-500", text: "N" },
};

const POS_BG = {
  GK:  "bg-amber-500 text-gray-900",
  DEF: "bg-sky-500 text-white",
  MID: "bg-emerald-500 text-gray-900",
  FWD: "bg-rose-500 text-white",
};

function load(key, fb) {
  try {
    const v = localStorage.getItem(key);
    return v != null ? JSON.parse(v) : fb;
  } catch {
    return fb;
  }
}

function save(key, v) {
  try {
    localStorage.setItem(key, JSON.stringify(v));
  } catch {
    // Ignore quota / private-mode write failures
  }
}

function DeadlineCountdown({ deadline }) {
  const [now, setNow] = useState(null);
  useEffect(() => {
    const tick = () => setNow(Date.now());
    const immediate = setTimeout(tick, 0);
    const t = setInterval(tick, 1000);
    return () => {
      clearTimeout(immediate);
      clearInterval(t);
    };
  }, []);
  if (!deadline || now == null) return null;
  const diff = new Date(deadline).getTime() - now;
  if (diff <= 0) return <span className="text-red-400 font-bold text-xs">DEADLINE PASSED</span>;
  const d = Math.floor(diff / 86400000);
  const h = Math.floor((diff % 86400000) / 3600000);
  const m = Math.floor((diff % 3600000) / 60000);
  const s = Math.floor((diff % 60000) / 1000);
  const urgent = diff < 86400000;
  return (
    <span className={`font-mono font-bold text-sm tabular-nums ${urgent ? "text-red-400" : "text-white"}`}>
      {d > 0 && `${d}d `}{h}h {m}m {s}s
    </span>
  );
}

function FixtureBadge({ fixture, teamsMap }) {
  if (!fixture) return <span className="text-gray-600 text-[10px]">—</span>;
  const opp = teamsMap[fixture.opponent]?.short_name || "???";
  const fdr = fixture.difficulty || 3;
  const ha = fixture.is_home ? "H" : "A";
  return (
    <span className={`inline-flex items-center px-1.5 py-0.5 rounded text-[9px] font-bold ${FDR_BG[fdr] || FDR_BG[3]}`}>
      {opp} ({ha})
    </span>
  );
}

export default function TeamBuilder({ onAnalysisReady }) {
  const [players, setPlayers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState("");
  const [posFilter, setPosFilter] = useState("All");
  const [sortBy, setSortBy] = useState("total_points");

  const [squad, setSquad] = useState(() => load("fpl_squad", []));
  const [itb, setItb] = useState(() => load("fpl_itb", 0));
  const [freeTransfers, setFreeTransfers] = useState(() => load("fpl_ft", 1));
  const [chipsUsed, setChipsUsed] = useState(() => load("fpl_chips_used", []));

  const [gwInfo, setGwInfo] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analyzeError, setAnalyzeError] = useState(null);

  useEffect(() => {
    Promise.all([getPlayers(), getStatus()])
      .then(([p, s]) => { setPlayers(p); setGwInfo(s); })
      .catch(() => setError("Failed to load data. Is the backend running?"))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { save("fpl_squad", squad); }, [squad]);
  useEffect(() => { save("fpl_itb", itb); }, [itb]);
  useEffect(() => { save("fpl_ft", freeTransfers); }, [freeTransfers]);
  useEffect(() => { save("fpl_chips_used", chipsUsed); }, [chipsUsed]);

  const teamsMap = useMemo(() => {
    if (!gwInfo?.teams) return {};
    const m = {};
    for (const [id, t] of Object.entries(gwInfo.teams)) m[Number(id)] = t;
    return m;
  }, [gwInfo]);

  const nextFixturesByTeam = useMemo(() => {
    if (!gwInfo?.fixtures) return {};
    const m = {};
    for (const f of gwInfo.fixtures) {
      if (!m[f.home_team]) m[f.home_team] = { opponent: f.away_team, difficulty: f.home_difficulty, is_home: true, kickoff: f.kickoff_time };
      if (!m[f.away_team]) m[f.away_team] = { opponent: f.home_team, difficulty: f.away_difficulty, is_home: false, kickoff: f.kickoff_time };
    }
    return m;
  }, [gwInfo]);

  const squadIds = useMemo(() => new Set(squad.map((p) => p.player_id)), [squad]);
  const squadValue = useMemo(() => squad.reduce((s, p) => s + p.price, 0), [squad]);
  const squadFull = squad.length >= MAX_SQUAD;
  const slotsLeft = MAX_SQUAD - squad.length;

  const posCounts = useMemo(() => {
    const c = { GK: 0, DEF: 0, MID: 0, FWD: 0 };
    squad.forEach((p) => { if (c[p.position] !== undefined) c[p.position]++; });
    return c;
  }, [squad]);

  const clubCounts = useMemo(() => {
    const c = {};
    squad.forEach((p) => { c[p.team] = (c[p.team] || 0) + 1; });
    return c;
  }, [squad]);

  const chipsAvailable = useMemo(() => ALL_CHIPS.filter((c) => !chipsUsed.includes(c)), [chipsUsed]);

  const filtered = useMemo(() => {
    const q = search.toLowerCase();
    let list = players.filter(
      (p) => (posFilter === "All" || p.position === posFilter) && (q === "" || p.name.toLowerCase().includes(q))
    );
    const dir = sortBy === "price_asc" ? 1 : -1;
    const key = sortBy === "price_asc" || sortBy === "price_desc" ? "price"
      : sortBy === "team" ? "team_short" : "total_points";
    list.sort((a, b) => {
      const av = a[key] ?? 0, bv = b[key] ?? 0;
      if (typeof av === "string") return dir * av.localeCompare(bv);
      return dir * (bv - av);
    });
    return list;
  }, [players, search, posFilter, sortBy]);

  const canAdd = useCallback(
    (player) => {
      if (squadIds.has(player.player_id)) return false;
      if (squadFull) return false;
      if (posCounts[player.position] >= SQUAD_LIMITS[player.position]) return false;
      if ((clubCounts[player.team] || 0) >= MAX_PER_CLUB) return false;
      return true;
    },
    [squadIds, squadFull, posCounts, clubCounts]
  );

  const addPlayer = (p) => { if (canAdd(p)) setSquad((prev) => [...prev, p]); };
  const removePlayer = (id) => setSquad((prev) => prev.filter((p) => p.player_id !== id));
  const clearSquad = () => { setSquad([]); localStorage.removeItem("fpl_squad"); };
  const toggleChip = (chip) => setChipsUsed((prev) => prev.includes(chip) ? prev.filter((c) => c !== chip) : [...prev, chip]);
  const handleSlotClick = (position) => setPosFilter(position === "BENCH" || position === "SUB" ? "All" : position);

  const onDragEnd = (result) => {
    const { draggableId, destination } = result;
    if (!destination) return;
    if (draggableId.startsWith("new-")) {
      const rawId = parseInt(draggableId.replace("new-", ""), 10);
      const player = players.find((p) => p.player_id === rawId);
      if (player && canAdd(player)) setSquad((prev) => [...prev, player]);
    }
  };

  const runAnalysis = async () => {
    setAnalyzeError(null);
    setAnalyzing(true);
    try {
      const result = await analyzeSquad({
        squad: squad.map((p) => p.player_id),
        itb, free_transfers: freeTransfers, chips_available: chipsAvailable,
      });
      onAnalysisReady(result);
    } catch (err) {
      setAnalyzeError(err?.response?.data?.detail || "Analysis failed.");
    } finally {
      setAnalyzing(false);
    }
  };

  const nextGw = gwInfo?.next_gameweek;
  const deadline = gwInfo?.deadline_time;

  return (
    <DragDropContext onDragEnd={onDragEnd}>
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-3">

        {/* ── GW Header ── */}
        <div className="bg-[#37003c] rounded-t-xl px-4 py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div>
            <h2 className="text-white font-bold text-lg">Gameweek {nextGw || "…"}</h2>
            <p className="text-purple-200/70 text-xs">
              {deadline ? new Date(deadline).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "Loading…"}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-purple-200/60 text-[10px] uppercase font-semibold">Deadline</span>
            <DeadlineCountdown deadline={deadline} />
          </div>
        </div>

        {/* ── Stats bar ── */}
        <div className="bg-gray-900/80 border-x border-b border-white/5 rounded-b-xl mb-3 overflow-hidden">
          <div className="grid grid-cols-3 sm:grid-cols-6 divide-x divide-white/5">
            {[
              ["Squad", `${squad.length}/${MAX_SQUAD}`, squadFull ? "text-green-400" : "text-white"],
              ["Value", `£${squadValue.toFixed(1)}m`, "text-white"],
              ["ITB", `£${Number(itb).toFixed(1)}m`, "text-green-400"],
              ["FTs", String(freeTransfers), "text-cyan-400"],
              ["Chips", `${chipsAvailable.length}/4`, "text-purple-400"],
            ].map(([label, value, cls]) => (
              <div key={label} className="py-2 px-2 text-center">
                <p className="text-[8px] text-gray-500 uppercase tracking-wider font-semibold">{label}</p>
                <p className={`text-sm font-bold tabular-nums ${cls}`}>{value}</p>
              </div>
            ))}
          </div>
          {squad.length > 0 && (
            <div className="h-0.5 bg-gray-800">
              <div className={`h-0.5 transition-all ${squadFull ? "bg-green-500" : "bg-cyan-500"}`} style={{ width: `${(squad.length / MAX_SQUAD) * 100}%` }} />
            </div>
          )}
        </div>

        {/* ── Fixtures strip ── */}
        {gwInfo?.fixtures?.length > 0 && (
          <div className="mb-3 overflow-x-auto">
            <div className="flex gap-1.5 min-w-max px-1">
              {gwInfo.fixtures.map((f, i) => (
                <div key={i} className="bg-gray-900/60 border border-white/5 rounded-lg px-2.5 py-1.5 flex items-center gap-1.5 text-[10px]">
                  <span className={`px-1 py-0.5 rounded font-bold ${FDR_BG[f.home_difficulty]}`}>{f.home_team_short}</span>
                  <span className="text-gray-500 font-bold">vs</span>
                  <span className={`px-1 py-0.5 rounded font-bold ${FDR_BG[f.away_difficulty]}`}>{f.away_team_short}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="flex flex-col lg:flex-row gap-4">
          {/* ── Left: Pitch + Settings ── */}
          <div className="flex-1 min-w-0 space-y-3">
            {slotsLeft > 0 && (
              <div className="bg-[#37003c]/30 border border-purple-500/20 rounded-lg px-3 py-1.5 text-center">
                <p className="text-purple-300 text-xs font-medium">Add {slotsLeft} more player{slotsLeft !== 1 ? "s" : ""} to complete your squad</p>
              </div>
            )}

            <Pitch squad={squad} onRemove={removePlayer} onSlotClick={handleSlotClick} />

            {/* ── FPL Status ── */}
            <div className="bg-gray-900/60 border border-white/5 rounded-xl p-4 space-y-3">
              <h3 className="text-[11px] font-bold text-gray-400 uppercase tracking-wider">Your FPL Status</h3>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-[9px] text-gray-500 uppercase font-semibold mb-1 block">Money ITB (£m)</label>
                  <input type="number" min={0} max={105} step={0.1} value={itb}
                    onChange={(e) => setItb(Math.max(0, parseFloat(e.target.value) || 0))}
                    className="w-full bg-gray-800/80 border border-white/10 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:ring-1 focus:ring-green-500/50" />
                </div>
                <div>
                  <label className="text-[9px] text-gray-500 uppercase font-semibold mb-1 block">Free Transfers</label>
                  <input type="number" min={0} max={5} value={freeTransfers}
                    onChange={(e) => setFreeTransfers(Math.min(5, Math.max(0, Number(e.target.value) || 0)))}
                    className="w-full bg-gray-800/80 border border-white/10 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:ring-1 focus:ring-cyan-500/50" />
                </div>
              </div>
              <div>
                <label className="text-[9px] text-gray-500 uppercase font-semibold mb-1.5 block">Chips Available</label>
                <div className="flex flex-wrap gap-2">
                  {ALL_CHIPS.map((chip) => {
                    const used = chipsUsed.includes(chip);
                    return (
                      <button key={chip} onClick={() => toggleChip(chip)}
                        className={`px-3 py-1.5 rounded-lg text-[11px] font-bold transition-all border ${
                          used ? "bg-gray-800/60 border-white/5 text-gray-600 line-through" : "bg-[#37003c]/40 border-purple-500/25 text-purple-300 hover:bg-purple-500/15"
                        }`}
                      >
                        {CHIP_LABELS[chip]}
                      </button>
                    );
                  })}
                </div>
                <p className="text-[9px] text-gray-600 mt-1">Click to mark as used</p>
              </div>
            </div>

            {/* ── Analyse button ── */}
            <div className="flex gap-2">
              <button onClick={runAnalysis} disabled={!squadFull || analyzing}
                className={`flex-1 font-bold py-3 rounded-xl text-sm transition-all flex items-center justify-center gap-2 ${
                  squadFull ? "bg-[#00ff87] hover:bg-[#00e67a] text-gray-950 shadow-lg shadow-green-500/20" : "bg-gray-800 text-gray-500 cursor-not-allowed"
                }`}
              >
                {analyzing ? (
                  <><svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" /><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" /></svg>Analysing…</>
                ) : squadFull ? "Analyse My Team" : `Add ${slotsLeft} more player${slotsLeft !== 1 ? "s" : ""}`}
              </button>
              {squad.length > 0 && (
                <button onClick={clearSquad} className="px-5 py-3 rounded-xl text-sm text-gray-500 hover:text-red-400 hover:bg-red-500/10 border border-white/5 transition-all">Clear</button>
              )}
            </div>
            {analyzeError && <p className="text-red-400 text-xs text-center mt-1">{analyzeError}</p>}
          </div>

          {/* ── Right: Player List ── */}
          <div className="w-full lg:w-[400px] shrink-0">
            <div className="bg-gray-900/50 border border-white/5 rounded-xl overflow-hidden sticky top-16">
              <div className="px-4 py-3 border-b border-white/5">
                <h3 className="text-sm font-bold text-white mb-2">Player Selection</h3>
                <input type="text" placeholder="Search players…" value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="w-full bg-gray-800/80 border border-white/10 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:ring-1 focus:ring-green-500/50 mb-2" />
                <div className="flex gap-1 bg-gray-800/60 rounded-lg p-0.5">
                  {POSITIONS.map((pos) => (
                    <button key={pos} onClick={() => setPosFilter(pos)}
                      className={`flex-1 px-2 py-1.5 rounded-md text-[11px] font-bold transition-all ${posFilter === pos ? "bg-[#00ff87] text-gray-950" : "text-gray-400 hover:text-white"}`}>
                      {pos}
                    </button>
                  ))}
                </div>
                <div className="mt-2">
                  <select value={sortBy} onChange={(e) => setSortBy(e.target.value)}
                    className="w-full bg-gray-800/80 border border-white/10 rounded-lg px-2 py-1.5 text-[11px] text-gray-300 focus:outline-none focus:ring-1 focus:ring-green-500/50">
                    <option value="total_points">Sort: Points</option>
                    <option value="price_desc">Sort: Price ↓</option>
                    <option value="price_asc">Sort: Price ↑</option>
                    <option value="team">Sort: Team</option>
                  </select>
                </div>
              </div>

              {loading && (
                <div className="flex items-center justify-center py-16 text-gray-500 text-sm">
                  <svg className="animate-spin h-4 w-4 mr-2 text-green-400" viewBox="0 0 24 24" fill="none"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" /><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" /></svg>Loading…
                </div>
              )}
              {error && <div className="p-4"><p className="text-red-400 text-sm bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">{error}</p></div>}

              {!loading && !error && (
                <Droppable droppableId="player-list">
                  {(prov) => (
                    <div ref={prov.innerRef} {...prov.droppableProps}>
                      <div className="px-4 py-1.5 text-[11px] text-gray-500 border-b border-white/5">{filtered.length} players</div>
                      <div className="overflow-auto max-h-[540px]">
                        {filtered.map((p, idx) => {
                          const inSquad = squadIds.has(p.player_id);
                          const blocked = !inSquad && !canAdd(p);
                          const flag = STATUS_ICON[p.status];
                          const fixture = nextFixturesByTeam[p.team];
                          return (
                            <Draggable key={p.player_id} draggableId={`new-${p.player_id}`} index={idx} isDragDisabled={inSquad || blocked}>
                              {(dp, ds) => (
                                <div ref={dp.innerRef} {...dp.draggableProps} {...dp.dragHandleProps}
                                  onClick={() => !inSquad && addPlayer(p)}
                                  className={`flex items-center gap-2 px-3 py-2 border-b border-white/[0.03] transition-colors ${
                                    ds.isDragging ? "bg-green-500/10 shadow-lg rounded-lg"
                                    : inSquad ? "bg-green-500/[0.07]"
                                    : blocked ? "opacity-30 cursor-not-allowed"
                                    : "hover:bg-white/[0.03] cursor-pointer"
                                  }`}
                                  style={dp.draggableProps.style}
                                >
                                  {/* Photo + flag */}
                                  <div className="relative shrink-0">
                                    <div className="w-8 h-8 rounded-full bg-gray-800 border border-white/10 overflow-hidden">
                                      {p.photo ? (
                                        <img src={p.photo} alt="" className="w-full h-full object-cover object-top" loading="lazy" onError={(e) => { e.target.style.display = "none"; }} />
                                      ) : (
                                        <div className="w-full h-full flex items-center justify-center text-gray-600 text-xs font-bold">{(p.name || "?")[0]}</div>
                                      )}
                                    </div>
                                    {flag && (
                                      <div className={`absolute -bottom-0.5 -right-0.5 w-3.5 h-3.5 ${flag.bg} rounded-full flex items-center justify-center text-[7px] font-black text-white border border-gray-900`}>
                                        {flag.text}
                                      </div>
                                    )}
                                  </div>

                                  {/* Info */}
                                  <div className="min-w-0 flex-1">
                                    <div className="flex items-center gap-1.5">
                                      {inSquad && <span className="w-1.5 h-1.5 rounded-full bg-green-400 shrink-0" />}
                                      <p className="text-white text-[12px] font-semibold truncate">{p.name}</p>
                                      {p.news && <span className="text-gray-600 text-[9px] truncate max-w-[80px]" title={p.news}>{p.news}</span>}
                                    </div>
                                    <div className="flex items-center gap-1.5 mt-0.5">
                                      <span className={`px-1 py-px rounded text-[8px] font-bold ${POS_BG[p.position]}`}>{p.position}</span>
                                      <span className="text-gray-500 text-[10px]">{p.team_short || `T${p.team}`}</span>
                                      <span className="text-gray-700 text-[10px]">·</span>
                                      <span className="text-gray-400 text-[10px]">{p.total_points} pts</span>
                                      {fixture && (
                                        <>
                                          <span className="text-gray-700 text-[10px]">·</span>
                                          <FixtureBadge fixture={fixture} teamsMap={teamsMap} />
                                        </>
                                      )}
                                    </div>
                                  </div>

                                  {/* Price */}
                                  <span className="text-[#00ff87] text-[13px] font-bold tabular-nums shrink-0">£{p.price?.toFixed(1)}m</span>
                                </div>
                              )}
                            </Draggable>
                          );
                        })}
                      </div>
                      {prov.placeholder}
                    </div>
                  )}
                </Droppable>
              )}
            </div>
          </div>
        </div>
      </div>
    </DragDropContext>
  );
}
