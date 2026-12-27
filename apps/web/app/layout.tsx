import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "OPHION — Practice. Prove. Get Discovered.",
  description: "OPHION is a cybersecurity training and talent-assessment platform for real practical work, evidence-based progress, and trusted skill signals.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="font-sans antialiased">{children}</body>
    </html>
  );
}
