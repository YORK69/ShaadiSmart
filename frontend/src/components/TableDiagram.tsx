import type { Guest, Table } from "../types/seating";

interface TableDiagramProps {
  table: Table;
  seatedGuests: Guest[];
  compact?: boolean;
}

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function TableDiagram({
  table,
  seatedGuests,
  compact = false,
}: TableDiagramProps) {
  const totalSlots = Math.max(table.capacity, seatedGuests.length, 1);
  const size = compact ? 156 : 216;
  const center = size / 2;
  const orbitRadius = compact ? 54 : 76;
  const tableRadius = compact ? 31 : 43;
  const seatRadius = compact ? 10.5 : 13.5;
  const isOverCapacity = seatedGuests.length > table.capacity;

  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      role="img"
      aria-label={`${table.name}: ${seatedGuests.length} of ${table.capacity} seats filled`}
      className="mx-auto block select-none"
    >
      {/* Outer architectural guide ring */}
      <circle
        cx={center}
        cy={center}
        r={orbitRadius}
        fill="none"
        stroke="#B08A50"
        strokeOpacity="0.38"
        strokeWidth="0.9"
        strokeDasharray="2.5 3.5"
      />

      {/* Inner table linen */}
      <circle
        cx={center}
        cy={center}
        r={tableRadius}
        fill="#FFFDF9"
        stroke={isOverCapacity ? "#991B1B" : "#B08A50"}
        strokeWidth="1.4"
      />
      <circle
        cx={center}
        cy={center}
        r={tableRadius - 4.5}
        fill="none"
        stroke="#D8B9B3"
        strokeWidth="0.85"
      />

      <text
        x={center}
        y={center - 3}
        textAnchor="middle"
        fill="#34302D"
        fontSize={compact ? "10.5" : "12.5"}
        fontWeight="600"
        style={{ fontFamily: "var(--font-serif)" }}
      >
        {table.name.length > 13 ? `${table.name.slice(0, 12)}…` : table.name}
      </text>
      <text
        x={center}
        y={center + 11}
        textAnchor="middle"
        fill={isOverCapacity ? "#991B1B" : "#68605A"}
        fontSize={compact ? "8.5" : "9.5"}
        fontWeight="500"
      >
        {seatedGuests.length} of {table.capacity}
      </text>

      {Array.from({ length: totalSlots }).map((_, idx) => {
        const angle = (2 * Math.PI * idx) / totalSlots - Math.PI / 2;
        const sx = center + orbitRadius * Math.cos(angle);
        const sy = center + orbitRadius * Math.sin(angle);
        const guest = seatedGuests[idx];
        const occupied = Boolean(guest);
        const overflow = idx >= table.capacity;

        return (
          <g key={`${table.id}-seat-${idx}`}>
            <title>
              {guest
                ? `${guest.name}${guest.family_group ? ` (${guest.family_group})` : ""}`
                : "Available seat"}
            </title>
            <circle
              cx={sx}
              cy={sy}
              r={seatRadius}
              fill={
                overflow
                  ? "#991B1B"
                  : occupied
                    ? "#6B1F32"
                    : "#F8F4EC"
              }
              stroke={
                overflow
                  ? "#991B1B"
                  : occupied
                    ? "#B08A50"
                    : "#C8B89E"
              }
              strokeWidth={occupied ? "1.25" : "0.95"}
              strokeDasharray={occupied ? undefined : "2.5 2"}
            />
            {guest ? (
              <text
                x={sx}
                y={sy + 3.2}
                textAnchor="middle"
                fill="#F8F4EC"
                fontSize={compact ? "7.8" : "9.2"}
                fontWeight="600"
                letterSpacing="0.03em"
              >
                {initials(guest.name)}
              </text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}
