"use client";

import { useEffect, useState } from "react";
import { SherlockEmblem } from "@/components/brand/SherlockEmblem";

const INTRO_KEY = "mule-sherlock-intro-seen";

export function CinematicIntro() {
  const [visible, setVisible] = useState(false);
  const [leaving, setLeaving] = useState(false);

  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let seen = false;
    try { seen = window.sessionStorage.getItem(INTRO_KEY) === "1"; } catch { /* Continue without session persistence. */ }
    if (reduced || seen) return;
    const show = window.setTimeout(() => setVisible(true), 0);
    const finish = window.setTimeout(() => {
      try { window.sessionStorage.setItem(INTRO_KEY, "1"); } catch { /* The intro can still be dismissed for this mount. */ }
      setLeaving(true);
      window.setTimeout(() => setVisible(false), 520);
    }, 2900);
    return () => {
      window.clearTimeout(show);
      window.clearTimeout(finish);
    };
  }, []);

  function dismiss() {
    try { window.sessionStorage.setItem(INTRO_KEY, "1"); } catch { /* The intro can still be dismissed for this mount. */ }
    setLeaving(true);
    window.setTimeout(() => setVisible(false), 520);
  }

  if (!visible) return null;

  return (
    <div className={`cinematic-intro ${leaving ? "cinematic-intro--leave" : ""}`} role="dialog" aria-modal="true" aria-label="Mule Sherlock introduction">
      <div className="intro-grain" />
      <div className="intro-orbit intro-orbit--one" />
      <div className="intro-orbit intro-orbit--two" />
      <div className="intro-desk">
        <div className="intro-paper">
          <div className="paper-stamp">CASE FILE · 001</div>
          <div className="paper-rule" />
          <div className="paper-heading">Follow the money.</div>
          <div className="paper-subtitle">Every transaction leaves a clue.</div>
          <div className="paper-ledger">
            <span>TX-08421</span><i /><b>ACCT-1938</b><em>FLAGGED</em>
          </div>
          <div className="paper-ledger">
            <span>TX-08422</span><i /><b>ACCT-7712</b><em>TRACED</em>
          </div>
          <div className="paper-ledger">
            <span>TX-08423</span><i /><b>ACCT-4406</b><em>LINKED</em>
          </div>
          <div className="paper-seal">MS</div>
        </div>
        <div className="intro-lens"><div className="lens-glass"><span>TRACE</span><strong>01</strong></div><div className="lens-handle" /></div>
      </div>
      <div className="intro-brand">
        <SherlockEmblem className="h-14 w-14" />
        <div>
          <p className="intro-kicker">THE ART OF FINANCIAL INVESTIGATION</p>
          <h1>Mule <span>Sherlock</span></h1>
          <p className="intro-loading">Assembling the evidence <i /></p>
        </div>
      </div>
      <button className="intro-skip" onClick={dismiss}>Skip introduction <span>↗</span></button>
    </div>
  );
}
