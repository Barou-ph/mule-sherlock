import type { SVGProps } from "react";

export function SherlockEmblem({ className, ...props }: SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 64 64" fill="none" className={className} aria-hidden="true" {...props}>
      <path d="M32 3.5 54.5 12v17.2c0 14.2-8.8 24.5-22.5 31.3C16.3 53.7 7.5 43.4 7.5 29.2V12L32 3.5Z" fill="#38291F" stroke="#C3A77B" strokeWidth="2"/>
      <path d="M16 17.5c8.3-5.2 23.7-5.2 32 0" stroke="#8D5A3B" strokeWidth="1.2"/>
      <circle cx="28" cy="28" r="11.5" stroke="#E8DCC3" strokeWidth="3"/>
      <path d="m36.5 36.5 11 11" stroke="#C3A77B" strokeWidth="4" strokeLinecap="round"/>
      <path d="M23 28c1.4-3.1 3.5-4.7 6.4-4.7 2.5 0 4.2 1.2 5.2 3.1" stroke="#8D5A3B" strokeWidth="1.5" strokeLinecap="round"/>
      <path d="M20 47.5h17" stroke="#C3A77B" strokeWidth="1.2" opacity=".8"/>
    </svg>
  );
}
