"use client";

import { useCallback, useEffect, useState } from "react";
import { ArrowUpRight, Fingerprint, ScanSearch, X } from "lucide-react";

const LEDGER_ROWS = [
  ["AC-10482", "08:42:16", "$ 18,420.00"],
  ["AC-20813", "08:43:02", "$ 17,960.00"],
  ["AC-10482", "08:44:51", "$ 17,810.00"],
  ["AC-77109", "08:47:33", "$ 17,640.00"],
];

/** CSS 3D opening sequence. It is deliberately lightweight and can be replayed from the desk. */
export function SherlockIntro() {
  const [visible, setVisible] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [run, setRun] = useState(0);

  const dismiss = useCallback(() => {
    setLeaving(true);
    try { sessionStorage.setItem("ms-intro-seen-v3", "1"); } catch { /* storage can be unavailable */ }
    window.setTimeout(() => { setVisible(false); setLeaving(false); }, 900);
  }, []);

  const replay = useCallback(() => {
    setLeaving(false);
    setRun((n) => n + 1);
    setVisible(true);
  }, []);

  useEffect(() => {
    let shouldShow = true;
    try { shouldShow = sessionStorage.getItem("ms-intro-seen-v3") !== "1"; } catch { /* show when storage is unavailable */ }
    if (shouldShow) setVisible(true);
    const onReplay = () => replay();
    window.addEventListener("ms:replay-intro", onReplay);
    return () => window.removeEventListener("ms:replay-intro", onReplay);
  }, [replay]);

  useEffect(() => {
    if (!visible || leaving) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) return; // Keep the opening visible as a static, dismissible title scene.
    const timer = window.setTimeout(dismiss, 9200);
    return () => window.clearTimeout(timer);
  }, [visible, leaving, run, dismiss]);

  if (!visible) return null;
  return (
    <div key={run} className={`sherlock-intro ${leaving ? "is-leaving" : ""}`} role="dialog" aria-label="Mule Sherlock cinematic introduction" aria-modal="true">
      <div className="intro-grain" />
      <div className="intro-vignette" />
      <div className="intro-topline"><span>M.S. / FINANCIAL INTELLIGENCE</span><span>FIELD NOTE № 001 · CLASSIFIED</span></div>
      <div className="intro-stage" aria-hidden="true">
        <div className="intro-light-beam" />
        <div className="intro-desk-grid" />
        <div className="intro-ledger-wrap">
          <div className="intro-ledger">
            <div className="ledger-stamp">CONFIDENTIAL</div>
            <div className="ledger-smallcaps">LEDGER EXTRACT / 08:42 — 08:47</div>
            <div className="ledger-heading">The transaction ledger</div>
            <div className="ledger-rule" />
            {LEDGER_ROWS.map((r) => <div className="ledger-row" key={r[0] + r[1]}><span>{r[0]}</span><span>{r[1]}</span><b>{r[2]}</b></div>)}
            <div className="ledger-redaction"><Fingerprint size={15} /> PATTERN DETECTED <span className="ledger-seal">MS</span></div>
          </div>
          <div className="ledger-page page-back" />
          <div className="ledger-page page-under" />
        </div>
        <div className="intro-magnifier">
          <div className="magnifier-rim"><div className="magnifier-glass"><div className="magnifier-glint" /><span className="glass-scanline" /></div></div>
          <div className="magnifier-neck" /><div className="magnifier-handle"><span /></div>
        </div>
        <div className="intro-floating-token token-one">TX · 0842</div>
        <div className="intro-floating-token token-two">ACCOUNT LINK VERIFIED</div>
        <svg className="intro-traces" viewBox="0 0 900 520" fill="none"><path d="M72 378 C190 320 250 150 390 204 S610 338 820 92"/><path d="M110 90 C260 140 330 410 510 370 S690 220 840 410"/><path d="M210 470 C360 300 470 300 620 180"/><circle cx="390" cy="204" r="7"/><circle cx="510" cy="370" r="7"/><circle cx="820" cy="92" r="7"/><circle cx="620" cy="180" r="5"/></svg>
      </div>
      <div className="intro-copy">
        <div className="intro-kicker"><ScanSearch size={14} /> EVERY TRANSACTION LEAVES A CLUE</div>
        <h1>Mule <em>Sherlock</em></h1>
        <p>The art of financial investigation.</p>
        <div className="intro-progress"><span /></div>
        <div className="intro-bottom"><span>OBSERVE. CONNECT. INVESTIGATE.</span><button onClick={dismiss}>Enter investigation <ArrowUpRight size={15} /></button></div>
      </div>
      <button className="intro-close" onClick={dismiss} aria-label="Skip introduction"><X size={18} /> Skip intro</button>
    </div>
  );
}
