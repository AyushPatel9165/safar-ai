"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowLeftRight,
  Building2,
  Bus,
  Calendar,
  Plane,
  Search,
  SlidersHorizontal,
  TrainFront,
  Users,
} from "lucide-react";
import { DEFAULT_CITIES, fetchCities } from "@/lib/api";
import type { City, TravelMode } from "@/lib/types";

interface SearchCardProps {
  initialMode?: TravelMode;
  initialFrom?: string;
  initialTo?: string;
  initialDate?: string;
  initialReturnDate?: string;
  initialAdults?: number;
  initialCabinClass?: string;
  initialTravelClass?: string;
  initialBusType?: string;
  initialCity?: string;
  initialCheckIn?: string;
  initialCheckOut?: string;
  initialGuests?: number;
  compact?: boolean;
}

function defaultOffsetDate(days: number): string {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
}

function formatDisplayDate(isoDate: string): string {
  if (!isoDate) return "Select date";
  const parsed = new Date(`${isoDate}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return parsed.toLocaleDateString("en-IN", {
    weekday: "short",
    day: "2-digit",
    month: "short",
  });
}

export function SearchCard({
  initialMode = "flights",
  initialFrom = "Bhopal",
  initialTo = "Delhi",
  initialDate,
  initialReturnDate = "",
  initialAdults = 1,
  initialCabinClass = "economy",
  initialTravelClass = "",
  initialBusType = "",
  initialCity = "Delhi",
  initialCheckIn,
  initialCheckOut,
  initialGuests = 2,
  compact = false,
}: SearchCardProps) {
  const router = useRouter();
  const [cities, setCities] = useState<City[]>(DEFAULT_CITIES);
  const [mode, setMode] = useState<TravelMode>(initialMode);
  const [tripType, setTripType] = useState<"one-way" | "round-trip">(
    initialReturnDate ? "round-trip" : "one-way"
  );
  const [fromCity, setFromCity] = useState(initialFrom);
  const [toCity, setToCity] = useState(initialTo);
  const [date, setDate] = useState(initialDate || "");
  const [returnDate, setReturnDate] = useState(initialReturnDate);
  const [adults, setAdults] = useState(initialAdults);
  const [cabinClass, setCabinClass] = useState(initialCabinClass);
  const [travelClass, setTravelClass] = useState(initialTravelClass);
  const [busType, setBusType] = useState(initialBusType);
  const [hotelCity, setHotelCity] = useState(initialCity);
  const [checkIn, setCheckIn] = useState(initialCheckIn || "");
  const [checkOut, setCheckOut] = useState(initialCheckOut || "");
  const [guests, setGuests] = useState(initialGuests);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchCities().then(setCities);
    const id = setTimeout(() => {
      if (!initialDate) setDate(defaultOffsetDate(1));
      if (!initialCheckIn) setCheckIn(defaultOffsetDate(1));
      if (!initialCheckOut) setCheckOut(defaultOffsetDate(3));
    }, 0);
    return () => clearTimeout(id);
  }, [initialDate, initialCheckIn, initialCheckOut]);

  const handleSwap = () => {
    setFromCity(toCity);
    setToCity(fromCity);
  };

  const resolveCityName = (raw: string): string => {
    const cleaned = raw.trim();
    const match = cities.find(
      (c) =>
        c.name.toLowerCase() === cleaned.toLowerCase() ||
        (c.code && c.code.toLowerCase() === cleaned.toLowerCase()) ||
        (c.code && `${c.name} (${c.code})`.toLowerCase() === cleaned.toLowerCase())
    );
    return match ? match.name : cleaned;
  };

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    if (mode === "hotels") {
      const cleanCity = resolveCityName(hotelCity);
      if (!cleanCity || !checkIn || !checkOut) {
        setError("City, Check-in, and Check-out dates are required.");
        return;
      }
      if (checkOut <= checkIn) {
        setError("Check-out date must be after Check-in.");
        return;
      }
      setError("");
      const hotelParams = new URLSearchParams({
        mode: "hotels",
        city: cleanCity,
        check_in: checkIn,
        check_out: checkOut,
        guests: String(guests),
      });
      router.push(`/results?${hotelParams.toString()}`);
      return;
    }

    const cleanFrom = resolveCityName(fromCity);
    const cleanTo = resolveCityName(toCity);
    if (!cleanFrom || !cleanTo || !date) {
      setError("From, To, and Date are required.");
      return;
    }
    if (cleanFrom.toLowerCase() === cleanTo.toLowerCase()) {
      setError("Origin and Destination must be different.");
      return;
    }
    setError("");
    const params = new URLSearchParams({
      mode,
      from: cleanFrom,
      to: cleanTo,
      date,
    });
    if (mode === "flights") {
      params.set("adults", String(adults));
      params.set("cabin_class", cabinClass);
      if (tripType === "round-trip" && returnDate) {
        params.set("return_date", returnDate);
      }
    } else if (mode === "trains" && travelClass) {
      params.set("travel_class", travelClass);
    } else if (mode === "buses" && busType) {
      params.set("bus_type", busType);
    }
    router.push(`/results?${params.toString()}`);
  };

  const tabs: { id: TravelMode; label: string; Icon: typeof Plane }[] = [
    { id: "flights", label: "Flights", Icon: Plane },
    { id: "trains", label: "Trains", Icon: TrainFront },
    { id: "buses", label: "Buses", Icon: Bus },
    { id: "hotels", label: "Hotels", Icon: Building2 },
  ];

  const ActiveModeIcon = tabs.find((t) => t.id === mode)?.Icon ?? Plane;

  const formatCityDisplay = (value: string): string | null => {
    const cleaned = value.trim().toLowerCase();
    const match = cities.find(
      (c) =>
        c.name.toLowerCase() === cleaned ||
        (c.code && c.code.toLowerCase() === cleaned)
    );
    return match?.code ?? null;
  };

  const fromCode = formatCityDisplay(fromCity);
  const toCode = formatCityDisplay(toCity);
  const hotelCode = formatCityDisplay(hotelCity);

  return (
    <form
      onSubmit={handleSubmit}
      className={`rounded-2xl border border-slate-200 bg-white shadow-xl ${
        compact ? "p-4" : "p-5 sm:p-6"
      }`}
    >
      <datalist id="safar-cities">
        {cities.map((city) => (
          <option key={city.name} value={city.name}>
            {city.code ? `${city.name} (${city.code})` : `${city.name} (No airport)`}
          </option>
        ))}
      </datalist>

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div role="tablist" aria-label="Travel mode" className="flex flex-wrap gap-2">
          {tabs.map(({ id, label, Icon }) => {
            const active = mode === id;
            return (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setMode(id)}
                className={`flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-bold transition ${
                  active
                    ? "bg-blue-900 text-white shadow-sm"
                    : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                }`}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                <span>{label}</span>
              </button>
            );
          })}
        </div>

        {mode === "flights" && (
          <div className="flex items-center gap-4 text-xs font-bold text-slate-700">
            <label className="flex cursor-pointer items-center gap-1.5">
              <input
                type="radio"
                name="tripType"
                value="one-way"
                checked={tripType === "one-way"}
                onChange={() => {
                  setTripType("one-way");
                  setReturnDate("");
                }}
                className="accent-blue-800"
              />
              <span>One-way</span>
            </label>
            <label className="flex cursor-pointer items-center gap-1.5">
              <input
                type="radio"
                name="tripType"
                value="round-trip"
                checked={tripType === "round-trip"}
                onChange={() => setTripType("round-trip")}
                className="accent-blue-800"
              />
              <span>Round-trip</span>
            </label>
          </div>
        )}
      </div>

      {mode === "hotels" ? (
        <div className="flex flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm lg:flex-row lg:items-stretch">
          <div className="flex min-w-0 flex-[1.4] items-center gap-3 border-b border-slate-200 px-4 py-3 transition focus-within:bg-blue-50/40 hover:bg-slate-50/60 lg:border-b-0 lg:border-r">
            <Building2 className="h-5 w-5 shrink-0 text-blue-700" aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <label
                htmlFor="hotel-city"
                className="block text-[11px] font-semibold text-slate-400"
              >
                City
              </label>
              <div className="flex items-center gap-1.5">
                {hotelCode && (
                  <span className="shrink-0 text-xs font-extrabold text-slate-500">
                    {hotelCode} -
                  </span>
                )}
                <input
                  id="hotel-city"
                  list="safar-cities"
                  value={hotelCity}
                  onChange={(e) => setHotelCity(e.target.value)}
                  placeholder="Select or type city"
                  className="w-full min-w-0 bg-transparent text-sm font-bold text-slate-900 placeholder:text-slate-400 focus:outline-none"
                />
              </div>
            </div>
          </div>

          <div className="relative flex min-w-0 flex-1 items-center gap-3 border-b border-slate-200 px-4 py-3 transition focus-within:bg-blue-50/40 hover:bg-slate-50/60 lg:border-b-0 lg:border-r">
            <Calendar className="h-5 w-5 shrink-0 text-slate-500" aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <label
                htmlFor="check-in"
                className="block text-[11px] font-semibold text-slate-400"
              >
                Check-in
              </label>
              <p className="truncate text-sm font-bold text-slate-900">
                {formatDisplayDate(checkIn)}
              </p>
            </div>
            <input
              id="check-in"
              type="date"
              aria-label="Check-in date"
              value={checkIn}
              onChange={(e) => setCheckIn(e.target.value)}
              className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
            />
          </div>

          <div className="relative flex min-w-0 flex-1 items-center gap-3 border-b border-slate-200 px-4 py-3 transition focus-within:bg-blue-50/40 hover:bg-slate-50/60 lg:border-b-0 lg:border-r">
            <Calendar className="h-5 w-5 shrink-0 text-slate-500" aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <label
                htmlFor="check-out"
                className="block text-[11px] font-semibold text-slate-400"
              >
                Check-out
              </label>
              <p className="truncate text-sm font-bold text-slate-900">
                {formatDisplayDate(checkOut)}
              </p>
            </div>
            <input
              id="check-out"
              type="date"
              aria-label="Check-out date"
              value={checkOut}
              min={checkIn}
              onChange={(e) => setCheckOut(e.target.value)}
              className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
            />
          </div>

          <div className="flex min-w-0 flex-1 items-center gap-3 border-b border-slate-200 px-4 py-3 transition focus-within:bg-blue-50/40 hover:bg-slate-50/60 lg:border-b-0">
            <Users className="h-5 w-5 shrink-0 text-slate-500" aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <label
                htmlFor="hotel-guests"
                className="block text-[11px] font-semibold text-slate-400"
              >
                Guests
              </label>
              <select
                id="hotel-guests"
                value={guests}
                onChange={(e) => setGuests(Number(e.target.value))}
                className="w-full cursor-pointer bg-transparent text-sm font-bold text-slate-900 focus:outline-none"
              >
                {[1, 2, 3, 4, 5, 6].map((count) => (
                  <option key={count} value={count}>
                    {count} {count === 1 ? "Guest" : "Guests"}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <button
            type="submit"
            className="flex shrink-0 items-center justify-center gap-2 bg-orange-500 px-8 py-3.5 text-sm font-black uppercase tracking-wider text-white transition hover:bg-orange-600 lg:min-w-[140px] lg:py-0"
          >
            <Search className="h-4 w-4" aria-hidden="true" />
            <span>SEARCH</span>
          </button>
        </div>
      ) : (
        <div className="flex flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm lg:flex-row lg:items-stretch">
          <div className="relative flex min-w-0 flex-[1.2] items-center gap-3 border-b border-slate-200 px-4 py-3 transition focus-within:bg-blue-50/40 hover:bg-slate-50/60 lg:border-b-0 lg:border-r lg:pr-7">
            <ActiveModeIcon className="h-5 w-5 shrink-0 text-blue-700" aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <label
                htmlFor="from-city"
                className="block text-[11px] font-semibold text-slate-400"
              >
                From
              </label>
              <div className="flex items-center gap-1.5">
                {fromCode && (
                  <span className="shrink-0 text-xs font-extrabold text-slate-500">
                    {fromCode} -
                  </span>
                )}
                <input
                  id="from-city"
                  list="safar-cities"
                  value={fromCity}
                  onChange={(e) => setFromCity(e.target.value)}
                  placeholder="Origin city"
                  className="w-full min-w-0 bg-transparent text-sm font-bold text-slate-900 placeholder:text-slate-400 focus:outline-none"
                />
              </div>
            </div>

            <button
              type="button"
              onClick={handleSwap}
              aria-label="Swap origin and destination"
              className="absolute -bottom-4 right-4 z-10 flex h-8 w-8 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-600 shadow-sm transition hover:border-blue-400 hover:text-blue-700 lg:-right-4 lg:bottom-auto lg:top-1/2 lg:-translate-y-1/2"
            >
              <ArrowLeftRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>

          <div className="flex min-w-0 flex-[1.2] items-center gap-3 border-b border-slate-200 px-4 py-3 transition focus-within:bg-blue-50/40 hover:bg-slate-50/60 lg:border-b-0 lg:border-r lg:pl-7">
            <ActiveModeIcon className="h-5 w-5 shrink-0 text-blue-700" aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <label
                htmlFor="to-city"
                className="block text-[11px] font-semibold text-slate-400"
              >
                To
              </label>
              <div className="flex items-center gap-1.5">
                {toCode && (
                  <span className="shrink-0 text-xs font-extrabold text-slate-500">
                    {toCode} -
                  </span>
                )}
                <input
                  id="to-city"
                  list="safar-cities"
                  value={toCity}
                  onChange={(e) => setToCity(e.target.value)}
                  placeholder="Destination city"
                  className="w-full min-w-0 bg-transparent text-sm font-bold text-slate-900 placeholder:text-slate-400 focus:outline-none"
                />
              </div>
            </div>
          </div>

          <div className="relative flex min-w-0 flex-1 items-center gap-3 border-b border-slate-200 px-4 py-3 transition focus-within:bg-blue-50/40 hover:bg-slate-50/60 lg:border-b-0 lg:border-r">
            <Calendar className="h-5 w-5 shrink-0 text-slate-500" aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <label
                htmlFor="travel-date"
                className="block text-[11px] font-semibold text-slate-400"
              >
                Departure Date
              </label>
              <p className="truncate text-sm font-bold text-slate-900">
                {formatDisplayDate(date)}
              </p>
            </div>
            <input
              id="travel-date"
              type="date"
              aria-label="Departure Date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
              className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
            />
          </div>

          {mode === "flights" && tripType === "round-trip" && (
            <div className="relative flex min-w-0 flex-1 items-center gap-3 border-b border-slate-200 px-4 py-3 transition focus-within:bg-blue-50/40 hover:bg-slate-50/60 lg:border-b-0 lg:border-r">
              <Calendar className="h-5 w-5 shrink-0 text-slate-500" aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <label
                  htmlFor="return-date"
                  className="block text-[11px] font-semibold text-slate-400"
                >
                  Return Date
                </label>
                <p className="truncate text-sm font-bold text-slate-900">
                  {formatDisplayDate(returnDate)}
                </p>
              </div>
              <input
                id="return-date"
                type="date"
                aria-label="Return Date"
                value={returnDate}
                min={date}
                onChange={(e) => setReturnDate(e.target.value)}
                className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
              />
            </div>
          )}

          {mode === "flights" && (
            <div className="flex min-w-0 flex-[1.2] items-center gap-3 border-b border-slate-200 px-4 py-3 transition focus-within:bg-blue-50/40 hover:bg-slate-50/60 lg:border-b-0">
              <Users className="h-5 w-5 shrink-0 text-slate-500" aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <label
                  htmlFor="travellers-class"
                  className="block text-[11px] font-semibold text-slate-400"
                >
                  Travellers &amp; Class
                </label>
                <div className="flex items-center gap-1.5">
                  <select
                    id="travellers-class"
                    aria-label="Travellers"
                    value={adults}
                    onChange={(e) => setAdults(Number(e.target.value))}
                    className="min-w-0 cursor-pointer bg-transparent text-sm font-bold text-slate-900 focus:outline-none"
                  >
                    {[1, 2, 3, 4, 5, 6].map((count) => (
                      <option key={count} value={count}>
                        {count} {count === 1 ? "Adult" : "Adults"}
                      </option>
                    ))}
                  </select>
                  <span className="text-slate-300">·</span>
                  <select
                    aria-label="Cabin class"
                    value={cabinClass}
                    onChange={(e) => setCabinClass(e.target.value)}
                    className="min-w-0 cursor-pointer bg-transparent text-sm font-bold text-slate-900 focus:outline-none"
                  >
                    <option value="economy">Economy</option>
                    <option value="premium_economy">Prem. Eco</option>
                    <option value="business">Business</option>
                    <option value="first">First</option>
                  </select>
                </div>
              </div>
            </div>
          )}

          {mode === "trains" && (
            <div className="flex min-w-0 flex-1 items-center gap-3 border-b border-slate-200 px-4 py-3 transition focus-within:bg-blue-50/40 hover:bg-slate-50/60 lg:border-b-0">
              <SlidersHorizontal className="h-5 w-5 shrink-0 text-slate-500" aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <label
                  htmlFor="train-class"
                  className="block text-[11px] font-semibold text-slate-400"
                >
                  Class
                </label>
                <select
                  id="train-class"
                  value={travelClass}
                  onChange={(e) => setTravelClass(e.target.value)}
                  className="w-full cursor-pointer bg-transparent text-sm font-bold text-slate-900 focus:outline-none"
                >
                  <option value="">All Classes</option>
                  <option value="SL">Sleeper (SL)</option>
                  <option value="3A">AC 3 Tier (3A)</option>
                  <option value="2A">AC 2 Tier (2A)</option>
                  <option value="1A">First AC (1A)</option>
                </select>
              </div>
            </div>
          )}

          {mode === "buses" && (
            <div className="flex min-w-0 flex-1 items-center gap-3 border-b border-slate-200 px-4 py-3 transition focus-within:bg-blue-50/40 hover:bg-slate-50/60 lg:border-b-0">
              <SlidersHorizontal className="h-5 w-5 shrink-0 text-slate-500" aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <label
                  htmlFor="bus-type"
                  className="block text-[11px] font-semibold text-slate-400"
                >
                  Bus Type
                </label>
                <select
                  id="bus-type"
                  value={busType}
                  onChange={(e) => setBusType(e.target.value)}
                  className="w-full cursor-pointer bg-transparent text-sm font-bold text-slate-900 focus:outline-none"
                >
                  <option value="">All Bus Types</option>
                  <option value="AC sleeper">AC Sleeper</option>
                  <option value="AC seater">AC Seater</option>
                  <option value="non-AC seater">Non-AC Seater</option>
                </select>
              </div>
            </div>
          )}

          <button
            type="submit"
            className="flex shrink-0 items-center justify-center gap-2 bg-orange-500 px-8 py-3.5 text-sm font-black uppercase tracking-wider text-white transition hover:bg-orange-600 lg:min-w-[140px] lg:py-0"
          >
            <Search className="h-4 w-4" aria-hidden="true" />
            <span>SEARCH</span>
          </button>
        </div>
      )}

      {error && (
        <p role="alert" className="mt-3 text-sm font-semibold text-red-600">
          {error}
        </p>
      )}
    </form>
  );
}
