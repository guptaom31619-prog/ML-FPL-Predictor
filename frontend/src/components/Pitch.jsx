import { Droppable, Draggable } from "@hello-pangea/dnd";

const ROWS = [
  { pos: "GK",  slots: 2 },
  { pos: "DEF", slots: 5 },
  { pos: "MID", slots: 5 },
  { pos: "FWD", slots: 3 },
];

const JERSEY_BG = {
  GK:  "from-yellow-500 to-amber-600",
  DEF: "from-sky-500 to-blue-600",
  MID: "from-emerald-500 to-green-600",
  FWD: "from-rose-500 to-red-600",
};

const STATUS_FLAG = {
  i: { color: "bg-red-500",    label: "!" },
  s: { color: "bg-red-500",    label: "S" },
  u: { color: "bg-red-500",    label: "!" },
  d: { color: "bg-amber-500",  label: "?" },
  n: { color: "bg-amber-500",  label: "N" },
};

function StatusFlag({ status, news }) {
  const flag = STATUS_FLAG[status];
  if (!flag) return null;
  return (
    <div className="absolute -top-1 -left-1 z-30 group/flag">
      <div className={`w-4 h-4 ${flag.color} rounded-full flex items-center justify-center text-[8px] font-black text-white shadow-md`}>
        {flag.label}
      </div>
      {news && (
        <div className="absolute left-5 top-0 hidden group-hover/flag:block bg-gray-900 border border-white/10 rounded-md px-2 py-1 text-[10px] text-gray-300 whitespace-nowrap z-50 shadow-xl">
          {news}
        </div>
      )}
    </div>
  );
}

function PlayerTokenInner({ player, onRemove }) {
  const pos = player.position;
  const hasFlag = player.status && player.status !== "a";
  return (
    <div className="flex flex-col items-center gap-0.5 group">
      <div className="relative">
        {hasFlag && <StatusFlag status={player.status} news={player.news} />}
        {onRemove && (
          <button
            onClick={(e) => { e.stopPropagation(); onRemove(player.player_id); }}
            className="absolute -top-1.5 -right-1.5 w-5 h-5 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity z-20 shadow-lg"
          >
            ×
          </button>
        )}
        <div className={`w-[50px] h-[58px] sm:w-[56px] sm:h-[64px] rounded-lg bg-gradient-to-b ${JERSEY_BG[pos]} border border-white/20 shadow-lg overflow-hidden relative`}>
          {player.photo ? (
            <img
              src={player.photo}
              alt={player.name}
              className="absolute inset-0 w-full h-full object-cover object-top"
              loading="lazy"
              onError={(e) => { e.target.style.display = "none"; }}
            />
          ) : (
            <div className="absolute inset-0 flex items-center justify-center">
              <span className="text-white/80 font-black text-lg">{(player.name || "?")[0]}</span>
            </div>
          )}
        </div>
      </div>
      <div className="bg-gray-900/95 border border-gray-700/50 rounded px-1 py-px text-center min-w-[54px] max-w-[76px] shadow-md">
        <p className="text-white text-[9px] font-bold truncate leading-tight">{player.name}</p>
        <p className="text-emerald-400 text-[8px] font-semibold">
          {player.adjusted_points != null
            ? `${Number(player.adjusted_points).toFixed(1)} pts`
            : `£${player.price?.toFixed(1)}m`}
        </p>
      </div>
    </div>
  );
}

function DraggableToken({ player, index, onRemove }) {
  return (
    <Draggable draggableId={String(player.player_id)} index={index}>
      {(prov, snap) => (
        <div
          ref={prov.innerRef}
          {...prov.draggableProps}
          {...prov.dragHandleProps}
          className={`cursor-grab active:cursor-grabbing transition-transform ${snap.isDragging ? "scale-110 z-50" : ""}`}
          style={prov.draggableProps.style}
        >
          <PlayerTokenInner player={player} onRemove={onRemove} />
        </div>
      )}
    </Draggable>
  );
}

function EmptySlot({ position, onClick }) {
  return (
    <div className="flex flex-col items-center gap-0.5 cursor-pointer group" onClick={() => onClick?.(position)}>
      <div className="w-[50px] h-[58px] sm:w-[56px] sm:h-[64px] rounded-lg border-2 border-dashed border-white/15 flex items-center justify-center bg-white/[0.03] group-hover:bg-white/10 group-hover:border-white/25 transition-all">
        <span className="text-white/20 text-xl group-hover:text-white/40 transition-colors">+</span>
      </div>
      <div className="bg-gray-800/30 rounded px-1 py-px min-w-[54px] text-center">
        <p className="text-gray-600 text-[8px] font-semibold">{position}</p>
      </div>
    </div>
  );
}

function InteractiveRow({ position, players, emptySlots, onRemove, onSlotClick }) {
  return (
    <Droppable droppableId={`pitch-${position}`} direction="horizontal">
      {(prov, snap) => (
        <div
          ref={prov.innerRef}
          {...prov.droppableProps}
          className={`flex justify-center gap-2 sm:gap-3 flex-wrap px-2 py-0.5 min-h-[82px] items-start rounded-lg transition-colors ${
            snap.isDraggingOver ? "bg-white/5" : ""
          }`}
        >
          {players.map((p, i) => (
            <DraggableToken key={p.player_id} player={p} index={i} onRemove={onRemove} />
          ))}
          {Array.from({ length: emptySlots }).map((_, i) => (
            <EmptySlot key={`e-${position}-${i}`} position={position} onClick={onSlotClick} />
          ))}
          {prov.placeholder}
        </div>
      )}
    </Droppable>
  );
}

function StaticRow({ players }) {
  return (
    <div className="flex justify-center gap-2 sm:gap-3 flex-wrap px-2 py-0.5 min-h-[82px] items-start">
      {players.map((p) => (
        <PlayerTokenInner key={p.player_id} player={p} />
      ))}
    </div>
  );
}

function PitchBg({ children, minHeight = 420 }) {
  return (
    <div
      className="relative w-full rounded-2xl overflow-hidden"
      style={{ background: "linear-gradient(180deg, #0d6b2e 0%, #0f8a3a 20%, #11a044 40%, #0f8a3a 60%, #0d6b2e 80%, #0a5524 100%)" }}
    >
      <div className="absolute inset-0 pointer-events-none">
        <div className="absolute inset-3 border border-white/15 rounded-lg" />
        <div className="absolute left-3 right-3 border-t border-white/15" style={{ top: "50%" }} />
        <div className="absolute border border-white/10 rounded-full" style={{ width: 90, height: 90, top: "50%", left: "50%", transform: "translate(-50%, -50%)" }} />
        <div className="absolute bg-white/15 rounded-full" style={{ width: 6, height: 6, top: "50%", left: "50%", transform: "translate(-50%, -50%)" }} />
        <div className="absolute border border-white/10 rounded-b" style={{ width: "50%", height: "13%", top: 12, left: "25%" }} />
        <div className="absolute border border-white/10 rounded-b" style={{ width: "22%", height: "6%", top: 12, left: "39%" }} />
        <div className="absolute border border-white/10 rounded-t" style={{ width: "50%", height: "13%", bottom: 12, left: "25%" }} />
        <div className="absolute border border-white/10 rounded-t" style={{ width: "22%", height: "6%", bottom: 12, left: "39%" }} />
        {[20, 40, 60, 80].map((pct) => (
          <div key={pct} className="absolute left-0 right-0 h-[20%] bg-white/[0.015]" style={{ top: `${pct}%` }} />
        ))}
      </div>
      <div className="relative z-10 flex flex-col justify-between py-5 gap-0.5" style={{ minHeight }}>{children}</div>
    </div>
  );
}

export default function Pitch({ squad = [], onRemove, onSlotClick, readonly = false }) {
  const grouped = { GK: [], DEF: [], MID: [], FWD: [] };
  for (const p of squad) if (grouped[p.position]) grouped[p.position].push(p);

  if (readonly) {
    return (
      <PitchBg minHeight={350}>
        {ROWS.map(({ pos }) => <StaticRow key={pos} players={grouped[pos]} />)}
      </PitchBg>
    );
  }

  return (
    <PitchBg>
      {ROWS.map(({ pos, slots }) => (
        <InteractiveRow
          key={pos} position={pos} players={grouped[pos]}
          emptySlots={Math.max(0, slots - grouped[pos].length)}
          onRemove={onRemove} onSlotClick={onSlotClick}
        />
      ))}
    </PitchBg>
  );
}
