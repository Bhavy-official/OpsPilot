import type { Metadata } from "next";
import { Providers } from "@/components/Providers";
import "./globals.css";

export const metadata: Metadata = {
  title: "AegisOps — Evidence-Driven AI SRE & Controlled Remediation",
  description:
    "Investigate with evidence. Remediate with proof. Stateful LangGraph incident investigation, differential sandbox verification, and hash-bound human approvals.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
