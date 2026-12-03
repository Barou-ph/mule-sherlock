import type { Metadata } from "next";
import { Suspense } from "react";
import { SherlockChatWidget } from "@/components/layout/SherlockChatWidget";
import { Sidebar } from "@/components/layout/Sidebar";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Mule Sherlock", template: "%s · Mule Sherlock" },
  description: "Evidence-oriented investigation of mule-like account behavior in transaction networks.",
};

// Applies the saved theme and language before first paint so there is no flash.
const THEME_SCRIPT = `try{var t=localStorage.getItem("ms-theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t;var l=localStorage.getItem("ms-lang");if(l==="vi"||l==="en"){document.documentElement.dataset.lang=l;document.documentElement.lang=l;}}catch(e){}`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="vi" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="relative min-h-screen lg:flex">
        <div className="no-print momo-top-bar fixed inset-x-0 top-0 z-50 h-1" aria-hidden="true" />
        <div
          className="no-print pointer-events-none fixed inset-0 -z-10 overflow-hidden"
          aria-hidden="true"
        >
          <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-[radial-gradient(circle,rgba(216,45,139,0.10)_0%,transparent_70%)]" />
          <div className="absolute -bottom-32 left-1/4 h-80 w-80 rounded-full bg-[radial-gradient(circle,rgba(165,0,100,0.07)_0%,transparent_70%)]" />
        </div>
        <a
          href="#content"
          className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-accent focus:px-3 focus:py-2 focus:text-accent-ink"
        >
          Chuyển đến nội dung chính
        </a>
        <Suspense fallback={<div className="h-14 border-b border-line bg-surface lg:h-screen lg:w-64 lg:border-r" />}>
          <Sidebar />
        </Suspense>
        <main id="content" className="min-w-0 flex-1 px-4 pb-6 pt-7 sm:px-6 lg:px-10 lg:py-8">
          <div className="mx-auto max-w-7xl">{children}</div>
        </main>
        <Suspense fallback={null}>
          <SherlockChatWidget />
        </Suspense>
      </body>
    </html>
  );
}
