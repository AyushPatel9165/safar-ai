import Link from "next/link";
import { Building2, Bus, Car, Plane, TrainFront } from "lucide-react";

export function Header() {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <Link
          href="/"
          className="flex items-center gap-2 text-xl font-black tracking-tight text-blue-900"
          aria-label="Safar AI Home"
        >
          <span className="rounded-lg bg-blue-900 px-2 py-0.5 text-sm font-black text-white">
            S
          </span>
          <span>
            Safar <span className="text-orange-500">AI</span>
          </span>
        </Link>

        <nav
          aria-label="Main navigation"
          className="flex flex-wrap items-center gap-3 text-xs font-bold text-slate-700 sm:gap-5 sm:text-sm"
        >
          <Link
            href="/results?mode=flights"
            className="flex items-center gap-1.5 rounded-lg px-2 py-1 transition hover:bg-blue-50 hover:text-blue-800"
          >
            <Plane className="h-4 w-4 text-blue-700" aria-hidden="true" />
            <span>Flights</span>
          </Link>
          <Link
            href="/results?mode=trains"
            className="flex items-center gap-1.5 rounded-lg px-2 py-1 transition hover:bg-blue-50 hover:text-blue-800"
          >
            <TrainFront className="h-4 w-4 text-blue-700" aria-hidden="true" />
            <span>Trains</span>
          </Link>
          <Link
            href="/results?mode=buses"
            className="flex items-center gap-1.5 rounded-lg px-2 py-1 transition hover:bg-blue-50 hover:text-blue-800"
          >
            <Bus className="h-4 w-4 text-blue-700" aria-hidden="true" />
            <span>Buses</span>
          </Link>

          <Link
            href="/results?mode=hotels"
            className="flex items-center gap-1.5 rounded-lg px-2 py-1 transition hover:bg-blue-50 hover:text-blue-800"
          >
            <Building2 className="h-4 w-4 text-blue-700" aria-hidden="true" />
            <span>Hotels</span>
            <span className="rounded-full bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
              Coming soon
            </span>
          </Link>
          <Link
            href="/bookings"
            className="flex items-center gap-1.5 rounded-lg px-2 py-1 transition hover:bg-blue-50 hover:text-blue-800"
          >
            <span>My Bookings</span>
          </Link>

          <span
            aria-disabled="true"
            className="hidden cursor-not-allowed items-center gap-1.5 rounded-lg px-2 py-1 text-slate-400 md:flex"
          >
            <Car className="h-4 w-4" aria-hidden="true" />
            <span>Cabs</span>
            <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-500">
              Coming soon
            </span>
          </span>
        </nav>
      </div>
    </header>
  );
}
