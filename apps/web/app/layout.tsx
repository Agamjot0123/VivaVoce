import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { Suspense } from "react";
import { PresenterBar } from "@/components/patterns/presenter-bar";
import { BRAND } from "@/lib/brand";
import { APPLY_SCRIPT } from "@/lib/theme-script";
import { Providers } from "./providers";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: `${BRAND.name} — ${BRAND.tagline}`, template: `%s · ${BRAND.name}` },
  description: "Practise your project viva with an examiner that has read your code and report.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`} suppressHydrationWarning>
      <head>
        {/* D74: theme + dark class before first paint (no flash); the attributes differ from the server HTML */}
        <script dangerouslySetInnerHTML={{ __html: APPLY_SCRIPT }} />
      </head>
      <body className="flex min-h-full flex-col">
        <Providers>
          {children}
          <Suspense fallback={null}>
            <PresenterBar />
          </Suspense>
        </Providers>
      </body>
    </html>
  );
}
