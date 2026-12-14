import Link from "next/link";
import { Compass, ExternalLink, SlidersHorizontal, Sparkles } from "lucide-react";
import { SpeakYourTrip } from "@/components/FloatingChat";
import { SearchCard } from "@/components/SearchCard";

export default function HomePage() {
  const features = [
    {
      title: "Smart AI search",
      desc: "Ask Safar AI to find bus and train providers from one prompt.",
      Icon: Sparkles,
    },
    {
      title: "Effortless filters",
      desc: "Find the right option in seconds with price, time, and class filters.",
      Icon: SlidersHorizontal,
    },
    {
      title: "Built-in city guides",
      desc: "Explore sightseeing, food, and local transport tips in our city guides.",
      Icon: Compass,
    },
    {
      title: "Direct booking links",
      desc: "Direct redirect links to IRCTC for trains and redBus for buses.",
      Icon: ExternalLink,
    },
  ];

  const quickRoutes = [
    { label: "Bhopal → Delhi", mode: "flights", from: "Bhopal", to: "Delhi", tag: "Flights · Google Flights verified / IndiGo manual" },
    { label: "Indore → Mumbai", mode: "trains", from: "Indore", to: "Mumbai", tag: "Trains" },
    { label: "Pune → Mumbai", mode: "buses", from: "Pune", to: "Mumbai", tag: "Buses" },
    { label: "Delhi → Bangalore", mode: "flights", from: "Delhi", to: "Bangalore", tag: "Flights · Google Flights verified / IndiGo manual" },
  ];

  return (
    <div>
      <section className="bg-gradient-to-br from-blue-950 via-blue-900 to-blue-700 pb-24 pt-10 text-white">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h1 className="text-3xl font-black tracking-tight sm:text-4xl">
            Plan your next trip with Safar AI
          </h1>
          <p className="mt-2 max-w-3xl text-balance text-sm text-blue-100 sm:text-base">
            Search flights, trains, and buses, or ask the AI Assistant.{" "}
            <span className="inline-block rounded-full bg-white/15 px-2.5 py-0.5 text-xs font-bold text-amber-200">
              Hotels: Coming soon
            </span>
          </p>
          <div className="mt-6">
            <SpeakYourTrip />
          </div>
        </div>
      </section>

      <section className="mx-auto -mt-16 max-w-6xl px-4 sm:px-6">
        <SearchCard />
      </section>

      <section className="mx-auto max-w-6xl px-4 pt-10 sm:px-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {features.map(({ title, desc, Icon }) => (
            <div
              key={title}
              className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
            >
              <div className="inline-flex rounded-xl bg-orange-50 p-2 text-orange-600">
                <Icon className="h-5 w-5" aria-hidden="true" />
              </div>
              <h2 className="mt-3 text-sm font-bold text-slate-900">{title}</h2>
              <p className="mt-1 text-xs leading-relaxed text-slate-600">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-black text-slate-800">Popular Routes</h2>
          <span className="rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-bold text-amber-800">
            Hotels · Coming soon
          </span>
        </div>
        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {quickRoutes.map((route) => (
            <Link
              key={route.label}
              href={`/results?mode=${route.mode}&from=${route.from}&to=${route.to}`}
              className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-blue-400 hover:shadow-md"
            >
              <span className="inline-block rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-bold text-blue-800">
                {route.tag}
              </span>
              <p className="mt-2 font-bold text-slate-900">{route.label}</p>
              <p className="mt-1 text-xs text-slate-500">View options →</p>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
