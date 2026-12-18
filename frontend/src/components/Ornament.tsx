export function RoyalDivider({ className = "" }: { className?: string }) {
  return (
    <div
      className={`flex items-center justify-center gap-4 ${className}`}
      aria-hidden="true"
    >
      <span className="h-px flex-1 bg-gradient-to-r from-transparent via-[#B08A50]/40 to-[#B08A50]/65" />
      <svg
        width="32"
        height="12"
        viewBox="0 0 32 12"
        fill="none"
        className="shrink-0 text-[#B08A50]"
      >
        <path
          d="M16 1.2L19 6L16 10.8L13 6L16 1.2Z"
          stroke="currentColor"
          strokeWidth="1"
          fill="#F8F4EC"
        />
        <path
          d="M2 6H10.5M21.5 6H30"
          stroke="currentColor"
          strokeWidth="0.9"
          strokeOpacity="0.65"
        />
        <circle cx="16" cy="6" r="1.15" fill="#6B1F32" />
      </svg>
      <span className="h-px flex-1 bg-gradient-to-l from-transparent via-[#B08A50]/40 to-[#B08A50]/65" />
    </div>
  );
}

export function CrestMark({ className = "h-12 w-12 sm:h-14 sm:w-14" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 48 48"
      fill="none"
      aria-hidden="true"
      className={`shrink-0 ${className}`}
    >
      <rect
        x="1.5"
        y="1.5"
        width="45"
        height="45"
        rx="2.5"
        stroke="#B08A50"
        strokeWidth="1.25"
        fill="#6B1F32"
      />
      <rect
        x="5.5"
        y="5.5"
        width="37"
        height="37"
        rx="1.2"
        stroke="#D9C39E"
        strokeWidth="0.75"
        strokeOpacity="0.8"
      />
      {/* Corner accent dots */}
      <circle cx="8.5" cy="8.5" r="0.9" fill="#D9C39E" fillOpacity="0.85" />
      <circle cx="39.5" cy="8.5" r="0.9" fill="#D9C39E" fillOpacity="0.85" />
      <circle cx="8.5" cy="39.5" r="0.9" fill="#D9C39E" fillOpacity="0.85" />
      <circle cx="39.5" cy="39.5" r="0.9" fill="#D9C39E" fillOpacity="0.85" />
      {/* Heritage lotus diamond motif */}
      <path
        d="M24 10.5C26.7 15.6 30.8 18 33.8 24C29.8 26.4 26.7 30.2 24 37.5C21.3 30.2 18.2 26.4 14.2 24C17.2 18 21.3 15.6 24 10.5Z"
        stroke="#F8F4EC"
        strokeWidth="1.25"
        fill="#B08A50"
        fillOpacity="0.22"
      />
      <path
        d="M17.5 24C20 21.6 21.8 19.6 24 16.5C26.2 19.6 28 21.6 30.5 24C28 26.4 26.2 28.4 24 31.5C21.8 28.4 20 26.4 17.5 24Z"
        stroke="#D9C39E"
        strokeWidth="0.9"
        fill="none"
      />
      <circle cx="24" cy="24" r="2.2" fill="#F8F4EC" />
    </svg>
  );
}
