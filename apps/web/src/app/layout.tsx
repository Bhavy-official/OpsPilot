import type { Metadata } from "next";
import { Providers } from "@/components/Providers";
import "./globals.css";

export const metadata: Metadata = {
  title: "OpsPilot — Evidence-Driven AI SRE & Controlled Remediation",
  description:
    "Investigate with evidence. Remediate with proof. Stateful LangGraph incident investigation, counterfactual sandbox verification, and hash-bound human approval gates.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased selection:bg-indigo-500/30 selection:text-white">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
