import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Smart-Home IoT Gateway Dashboard",
  description: "Real-time monitoring, manual control, TinyRAG reasoning, and QR node provisioning",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
