import type { Metadata } from "next";
import "@fontsource/space-grotesk/500.css";
import "@fontsource/space-grotesk/600.css";
import "@fontsource/space-grotesk/700.css";
import "@fontsource/plus-jakarta-sans/400.css";
import "@fontsource/plus-jakarta-sans/500.css";
import "@fontsource/plus-jakarta-sans/600.css";
import "@fontsource/plus-jakarta-sans/700.css";
import "@fontsource/jetbrains-mono/400.css";
import "@fontsource/jetbrains-mono/500.css";
import "@fontsource/jetbrains-mono/600.css";
import "@fontsource/jetbrains-mono/700.css";
import "./globals.css";
import { AegisProvider } from "@/context/AegisContext";
import { AppShell } from "@/components/AppShell";

export const metadata: Metadata = {
  title: "AEGIS SRE — Post-Mortem Autonomous Agent & Blame-Loop Breaker",
  description:
    "HackwithHyderabad 4.0 | Team Bitstrom | Autonomous SRE learning agent powered by Hindsight Memory & Groq.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="font-sans antialiased bg-[#060913] text-slate-50 selection:bg-indigo-500/30 selection:text-indigo-200">
        <AegisProvider>
          <AppShell>{children}</AppShell>
        </AegisProvider>
      </body>
    </html>
  );
}
