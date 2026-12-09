import type { Metadata } from "next";
import "./globals.css";
import { Header } from "@/components/Header";
import { FloatingChat } from "@/components/FloatingChat";

export const metadata: Metadata = {
  title: "Safar AI — Smart Travel Search",
  description: "Compare flights, trains, and buses across India in one place.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full antialiased">
      <head>
        {/* eslint-disable-next-line @next/next/no-page-custom-font */}
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Lato:wght@400;700;900&display=swap"
        />
      </head>
      <body className="min-h-full flex flex-col bg-slate-50 font-sans text-slate-900">
        <Header />
        <main className="flex-1">{children}</main>
        <footer className="border-t border-slate-200 bg-white py-6 text-center text-xs text-slate-500">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <p className="font-semibold text-slate-700">Safar AI</p>
            <p className="mt-1">
              Flights Duffel test mode se aur trains/buses sample data se dikhaye jaate hain.
            </p>
          </div>
        </footer>
        <FloatingChat />
      </body>
    </html>
  );
}
