import type { Metadata } from "next";
import { Suspense } from "react";
import { Sidebar } from "@/components/layout/Sidebar";
import { SherlockIntro } from "@/components/layout/SherlockIntro";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Mule Sherlock", template: "%s · Mule Sherlock" },
  description: "Evidence-oriented investigation of mule-like account behavior in transaction networks.",
};

// Applies the saved theme before first paint so there is no light/dark flash.
const THEME_SCRIPT = `try{var t=localStorage.getItem("ms-theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="min-h-screen lg:flex">
        <SherlockIntro />
        <a
          href="#content"
          className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-accent focus:px-3 focus:py-2 focus:text-accent-ink"
        >
          Skip to content
        </a>
        <Suspense fallback={<div className="h-14 border-b border-line bg-surface lg:h-screen lg:w-64 lg:border-r" />}>
          <Sidebar />
        </Suspense>
        <main id="content" className="sherlock-main min-w-0 flex-1 px-4 py-6 sm:px-6 lg:px-10 lg:py-8">
          <div className="mx-auto max-w-[1600px]">{children}</div>
        </main>
      </body>
    </html>
  );
}
