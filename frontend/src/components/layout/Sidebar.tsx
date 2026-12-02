"use client";

import { Database, FolderSearch, LayoutDashboard, Network, ShieldAlert, RotateCcw } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/components/ui/cn";
import { DatasetBadge } from "@/components/layout/DatasetBadge";
import { ThemeToggle } from "@/components/layout/ThemeToggle";

const NAV = [
  { href: "/", label: "Case board", sub: "Overview", icon: LayoutDashboard, code: "01" },
  { href: "/data", label: "Evidence archive", sub: "Data", icon: Database, code: "02" },
  { href: "/accounts", label: "Persons of interest", sub: "Accounts", icon: ShieldAlert, code: "03" },
  { href: "/network", label: "Connection map", sub: "Network", icon: Network, code: "04" },
  { href: "/investigations", label: "Case files", sub: "Investigations", icon: FolderSearch, code: "05" },
];
function isActive(pathname: string, href: string) { return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`); }

function SherlockMark() {
  return <svg viewBox="0 0 64 72" className="brand-mark" aria-hidden="true"><path d="M32 3 57 12v22c0 16-10 27-25 35C17 61 7 50 7 34V12L32 3Z"/><path d="M32 9 51 16v18c0 13-7 22-19 29C20 56 13 47 13 34V16L32 9Z"/><circle cx="31" cy="31" r="11"/><path d="m39 39 10 10M19 52h23"/></svg>;
}

export function Sidebar() {
  const pathname = usePathname();
  return <aside className="no-print sherlock-sidebar">
    <Link href="/" className="brand-lockup"><SherlockMark/><span className="brand-type"><strong>Mule Sherlock</strong><small>FINANCIAL INVESTIGATION</small></span></Link>
    <div className="sidebar-section-label"><span>Investigation desk</span><span className="sidebar-rule"/></div>
    <nav aria-label="Main" className="sherlock-nav">{NAV.map(({href,label,sub,icon:Icon,code})=>{const active=isActive(pathname,href);return <Link key={href} href={href} aria-current={active?"page":undefined} className={cn("sherlock-nav-link",active&&"active")}><span className="nav-code">{code}</span><Icon size={18}/><span className="nav-label"><b>{label}</b><small>{sub}</small></span><span className="nav-active-mark"/></Link>;})}</nav>
    <div className="sidebar-bottom"><DatasetBadge/><div className="sidebar-tools"><ThemeToggle/><span className="sidebar-version">M.S. / INTEL DESK</span></div><button className="replay-intro" type="button" onClick={() => window.dispatchEvent(new Event("ms:replay-intro"))}><RotateCcw size={13}/> Replay cinematic opening</button><blockquote>“The game is afoot.”<cite>— SHERLOCK HOLMES</cite></blockquote><p className="sidebar-disclaimer">Risk scores prioritize human review. They are not proof of wrongdoing.</p></div>
  </aside>;
}
