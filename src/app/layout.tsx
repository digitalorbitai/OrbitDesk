import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Dental Receptionist Dashboard",
  description: "AI receptionist call management dashboard",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
