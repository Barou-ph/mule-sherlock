"use client";

import { ArrowUpRight, ScanSearch, X } from "lucide-react";
import Image from "next/image";
import { useEffect, useRef } from "react";
import { useI18n } from "@/lib/i18n/useLang";
import "./SherlockIntro.css";
// 3D waving pose from https://momopartners.m-n.associates/tro-thu/momo/
import mascot from "./momo-mascot.webp";

const SESSION_KEY = "ms-intro-seen-v4";
const REPLAY_EVENT = "ms:replay-intro";
const INTRO_DURATION = 7000;
const LEDGER_ROWS = [
  ["AC-10482", "08:42:16", "$18,420.00"],
  ["AC-20813", "08:43:02", "$17,960.00"],
  ["AC-10482", "08:44:51", "$17,810.00"],
  ["AC-77109", "08:47:33", "$17,640.00"],
];

export function replaySherlockIntro() {
  window.dispatchEvent(new Event(REPLAY_EVENT));
}

export function SherlockIntro() {
  const { t } = useI18n();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const seenInMemory = useRef(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    let dismissTimer: number | undefined;
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

    function clearDismissTimer() {
      window.clearTimeout(dismissTimer);
    }

    function showIntro() {
      if (!dialog || dialog.open) return;
      dialog.showModal();
      seenInMemory.current = true;
      try { window.sessionStorage.setItem(SESSION_KEY, "1"); } catch { /* Fall back to memory. */ }
      if (!reducedMotion.matches) {
        dismissTimer = window.setTimeout(() => dialog.close(), INTRO_DURATION);
      }
    }

    window.addEventListener(REPLAY_EVENT, showIntro);
    dialog.addEventListener("close", clearDismissTimer);
    reducedMotion.addEventListener("change", clearDismissTimer);
    let seen = seenInMemory.current;
    try { seen ||= window.sessionStorage.getItem(SESSION_KEY) === "1"; } catch { /* Fall back to memory. */ }
    const initialTimer = !seen && !reducedMotion.matches ? window.setTimeout(showIntro, 0) : undefined;

    return () => {
      window.clearTimeout(initialTimer);
      clearDismissTimer();
      reducedMotion.removeEventListener("change", clearDismissTimer);
      dialog.removeEventListener("close", clearDismissTimer);
      window.removeEventListener(REPLAY_EVENT, showIntro);
      if (dialog.open) dialog.close();
    };
  }, []);

  return (
    <dialog ref={dialogRef} className="sherlock-intro" aria-labelledby="sherlock-intro-title" aria-describedby="sherlock-intro-tagline">
      <form method="dialog" className="sherlock-intro-frame">
        <button type="submit" className="sherlock-intro-skip">
          <span>{t.intro.skip}</span><X size={16} aria-hidden="true" />
        </button>
        <div className="sherlock-intro-copy">
          <p className="sherlock-intro-track"><ScanSearch size={19} aria-hidden="true" /> {t.brand.trackBadge}</p>
          <h1 id="sherlock-intro-title" className="sherlock-intro-title">Mule <span>Sherlock</span></h1>
          <p id="sherlock-intro-tagline" className="sherlock-intro-tagline">{t.brand.tagline}</p>
          <button type="submit" className="sherlock-intro-enter">
            {t.intro.enter}<ArrowUpRight size={20} aria-hidden="true" />
          </button>
        </div>
        <div className="sherlock-intro-scene">
          <div className="sherlock-intro-orbit" aria-hidden="true" />
          <div className="sherlock-intro-ledger" aria-hidden="true">
            <div className="sherlock-intro-ledger-title"><ScanSearch size={15} /> {t.intro.ledger}</div>
            {LEDGER_ROWS.map(([id, time, amount]) => (
              <div key={time} className="sherlock-intro-ledger-row"><span>{id}</span><span>{time}</span><b>{amount}</b></div>
            ))}
            <div className="sherlock-intro-scanline" />
          </div>
          <div className="sherlock-intro-lens" aria-hidden="true" />
          <Image
            src={mascot}
            alt={t.intro.mascot}
            className="sherlock-intro-mascot"
            sizes="(max-width: 640px) 45vw, (max-width: 900px) 30vw, 330px"
            unoptimized
          />
        </div>
        <div className="sherlock-intro-progress" aria-hidden="true" />
      </form>
    </dialog>
  );
}
