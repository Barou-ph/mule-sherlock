"use client";

import { useId } from "react";

interface BrandLogoProps {
  badge?: string;
  tagline?: string;
  compact?: boolean;
}

export function BrandMark({ className = "h-11 w-11" }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bgId = `ms-bg-${uid}`;
  const glowId = `ms-glow-${uid}`;
  const hubId = `ms-hub-${uid}`;

  return (
    <span className="relative inline-flex shrink-0 items-center justify-center rounded-2xl shadow-[0_8px_20px_-6px_rgba(165,0,100,0.55)] transition-transform duration-300 group-hover:scale-105 group-hover:-rotate-1">
      <svg
        viewBox="0 0 48 48"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className={className}
        aria-hidden="true"
      >
        <defs>
          <linearGradient id={bgId} x1="4" y1="3" x2="44" y2="45" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#7a004a" />
            <stop offset="52%" stopColor="#b80d6d" />
            <stop offset="100%" stopColor="#ec3e98" />
          </linearGradient>
          <radialGradient id={glowId} cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(34 12) rotate(130) scale(26)">
            <stop offset="0%" stopColor="#ff8fd1" stopOpacity="0.45" />
            <stop offset="100%" stopColor="#ff8fd1" stopOpacity="0" />
          </radialGradient>
          <linearGradient id={hubId} x1="24" y1="19" x2="31" y2="26" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#ffd166" />
            <stop offset="100%" stopColor="#ff7a00" />
          </linearGradient>
        </defs>

        {/* MoMo FinTech badge base */}
        <rect x="2" y="2" width="44" height="44" rx="13" fill={`url(#${bgId})`} />
        <rect x="2" y="2" width="44" height="44" rx="13" fill={`url(#${glowId})`} />
        <rect x="2.6" y="2.6" width="42.8" height="42.8" rx="12.4" stroke="rgba(255,255,255,0.24)" strokeWidth="1.2" />

        {/* Security shield crest */}
        <path
          d="M24 7.5L36.5 12.2V22.4C36.5 30.6 31.1 37.1 24 40.3C16.9 37.1 11.5 30.6 11.5 22.4V12.2L24 7.5Z"
          fill="rgba(255,255,255,0.08)"
          stroke="rgba(255,255,255,0.34)"
          strokeWidth="1.25"
          strokeLinejoin="round"
        />

        {/* Transaction network triad */}
        <path
          d="M16.5 17.5L27.5 22.5M16.5 29.5L27.5 22.5M16.5 17.5V29.5"
          stroke="rgba(255,255,255,0.72)"
          strokeWidth="1.65"
          strokeLinecap="round"
        />
        <circle cx="16.5" cy="17.5" r="2.25" fill="#ffffff" fillOpacity="0.92" />
        <circle cx="16.5" cy="29.5" r="2.25" fill="#ffffff" fillOpacity="0.92" />

        {/* Sherlock magnifying lens & flagged mule node */}
        <circle
          cx="27.5"
          cy="22.5"
          r="7.4"
          fill="rgba(255,255,255,0.14)"
          stroke="#ffffff"
          strokeWidth="2.35"
        />
        <path
          d="M23.3 18.7A5.1 5.1 0 0 1 28.8 17.4"
          stroke="rgba(255,255,255,0.8)"
          strokeWidth="1.2"
          strokeLinecap="round"
        />
        <line
          x1="32.9"
          y1="27.9"
          x2="38.5"
          y2="33.5"
          stroke="#ffffff"
          strokeWidth="3.2"
          strokeLinecap="round"
        />
        <circle cx="27.5" cy="22.5" r="4.5" fill="#ffb703" fillOpacity="0.28" />
        <circle cx="27.5" cy="22.5" r="2.8" fill={`url(#${hubId})`} stroke="#ffffff" strokeWidth="1.15" />
      </svg>
    </span>
  );
}

export function BrandLogo({ badge, tagline, compact = false }: BrandLogoProps) {
  return (
    <div className="min-w-0">
      <div className="flex items-center gap-3">
        <BrandMark className={compact ? "h-9 w-9" : "h-11 w-11"} />
        <div className="min-w-0">
          <span className="block font-serif text-[19px] font-bold leading-none tracking-tight text-ink">
            Mule <span className="momo-gradient-text">Sherlock</span>
          </span>
          {badge && (
            <span className="mt-1.5 inline-flex items-center gap-1.5 rounded-full border border-accent/20 bg-accent-soft px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-accent">
              <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
              {badge}
            </span>
          )}
        </div>
      </div>
      {tagline && <span className="mt-2.5 hidden text-xs text-ink-2 lg:block">{tagline}</span>}
    </div>
  );
}
