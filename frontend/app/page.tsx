import Link from "next/link";
import { Compass, ExternalLink, SlidersHorizontal, Sparkles } from "lucide-react";
import { SearchCard } from "@/components/SearchCard";

export default function HomePage() {
  const features = [
    {
      title: "AI se smart search",
      desc: "Ek Hinglish prompt likho aur flights, trains, buses ek saath compare karo.",
      Icon: Sparkles,
    },
    {
      title: "Filters bina jhanjhat",
      desc: "Price slider, time slots aur class filters se seconds me sahi option pao.",
      Icon: SlidersHorizontal,
    },
    {
      title: "City guides built-in",
      desc: "Ghoomne ki jagah, khana aur local transport tips AI Assistant se poochho.",
      Icon: Compass,
    },
    {
      title: "Direct booking links",
      desc: "Trains ke liye IRCTC aur buses ke liye redBus ke direct redirect links.",
      Icon: ExternalLink,
    },
  ];

  const quickRoutes = [
    { label: "Bhopal → Delhi", mode: "flights", from: "Bhopal", to: "Delhi", tag: "Flights" },
    { label: "Indore → Mumbai", mode: "trains", from: "Indore", to: "Mumbai", tag: "Trains" },
    { label: "Pune → Mumbai", mode: "buses", from: "Pune", to: "Mumbai", tag: "Buses" },
    { label: "Delhi → Bangalore", mode: "flights", from: "Delhi", to: "Bangalore", tag: "Flights" },
  ];

  return (
    <div>
      <section className="bg-gradient-to-br from-blue-950 via-blue-900 to-blue-700 pb-24 pt-12 text-white">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h1 className="text-3xl font-black tracking-tight sm:text-4xl">
            Safar AI ke saath apna agla safar plan karo
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-blue-100 sm:text-base">
            Flights, trains aur buses ek hi jagah compare karo — ya neeche right
            me AI Assistant se seedhe baat karo.
          </p>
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
        <h2 className="text-lg font-black text-slate-800">Popular Routes</h2>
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
              <p className="mt-1 text-xs text-slate-500">Options dekho →</p>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
