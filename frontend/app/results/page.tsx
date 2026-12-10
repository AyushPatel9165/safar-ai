"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { BookingModal } from "@/components/BookingModal";
import { SearchCard } from "@/components/SearchCard";
import {
  DEFAULT_CITIES,
  durationToMinutes,
  extractMinutes,
  fetchCities,
  formatDuration,
  formatLocalTime,
  formatPrice,
  searchBuses,
  searchFlights,
  searchHotels,
  searchTrains,
} from "@/lib/api";
import type {
  BusResult,
  City,
  FlightResult,
  HotelResult,
  TrainResult,
  TravelMode,
} from "@/lib/types";

type TimeSlot = "morning" | "afternoon" | "evening" | "night";
type SortBy = "cheapest" | "fastest" | "earliest" | "rating" | "stars";

function offsetIso(days: number): string {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
}

function matchesTimeSlot(timeStr: string | undefined, slots: TimeSlot[]): boolean {
  if (slots.length === 0) return true;
  const mins = extractMinutes(timeStr);
  const hour = Math.floor(mins / 60);
  return slots.some((slot) => {
    if (slot === "morning") return hour >= 5 && hour < 12;
    if (slot === "afternoon") return hour >= 12 && hour < 17;
    if (slot === "evening") return hour >= 17 && hour < 21;
    return hour >= 21 || hour < 5;
  });
}

function ResultsContent() {
  const searchParams = useSearchParams();
  const modeParam = (searchParams.get("mode") || "flights") as TravelMode;
  const mode: TravelMode = ["flights", "trains", "buses", "hotels"].includes(
    modeParam
  )
    ? modeParam
    : "flights";
  const fromCity = searchParams.get("from") || "Bhopal";
  const toCity = searchParams.get("to") || "Delhi";
  const dateParam = searchParams.get("date") || "";
  const returnDate = searchParams.get("return_date") || "";
  const adults = searchParams.get("adults") || "1";
  const cabinClass = searchParams.get("cabin_class") || "economy";
  const travelClassParam = searchParams.get("travel_class") || "";
  const busTypeParam = searchParams.get("bus_type") || "";
  const hotelCity = searchParams.get("city") || "Delhi";
  const checkInParam = searchParams.get("check_in") || "";
  const checkOutParam = searchParams.get("check_out") || "";
  const guestsParam = searchParams.get("guests") || "2";

  const [effectiveDate, setEffectiveDate] = useState(dateParam);
  const [effectiveCheckIn, setEffectiveCheckIn] = useState(checkInParam);
  const [effectiveCheckOut, setEffectiveCheckOut] = useState(checkOutParam);
  const [cities, setCities] = useState<City[]>(DEFAULT_CITIES);
  const [flights, setFlights] = useState<FlightResult[]>([]);
  const [trains, setTrains] = useState<TrainResult[]>([]);
  const [buses, setBuses] = useState<BusResult[]>([]);
  const [hotels, setHotels] = useState<HotelResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [wakingUp, setWakingUp] = useState(false);
  const [error, setError] = useState("");
  const [emptyMessage, setEmptyMessage] = useState("");

  const [maxPrice, setMaxPrice] = useState<number>(25000);
  const [timeSlots, setTimeSlots] = useState<TimeSlot[]>([]);
  const [stopsFilter, setStopsFilter] = useState<"all" | "0" | "1+">("all");
  const [selectedCategories, setSelectedCategories] = useState<string[]>([]);
  const [minStars, setMinStars] = useState<number>(0);
  const [selectedAmenities, setSelectedAmenities] = useState<string[]>([]);
  const [freeCancelOnly, setFreeCancelOnly] = useState<boolean>(false);
  const [sortBy, setSortBy] = useState<SortBy>("cheapest");
  const [bookingFlight, setBookingFlight] = useState<FlightResult | null>(null);
  const [bookingHotel, setBookingHotel] = useState<HotelResult | null>(null);

  useEffect(() => {
    fetchCities().then(setCities);
  }, []);

  useEffect(() => {
    const id = setTimeout(() => {
      setEffectiveDate(dateParam || offsetIso(1));
      setEffectiveCheckIn(checkInParam || offsetIso(1));
      setEffectiveCheckOut(checkOutParam || offsetIso(3));
    }, 0);
    return () => clearTimeout(id);
  }, [dateParam, checkInParam, checkOutParam]);

  useEffect(() => {
    const id = setTimeout(() => {
      setSelectedCategories([]);
      setStopsFilter("all");
      setTimeSlots([]);
      setMinStars(0);
      setSelectedAmenities([]);
      setFreeCancelOnly(false);
      setSortBy("cheapest");
      setMaxPrice(mode === "flights" ? 25000 : mode === "hotels" ? 8000 : 3500);
    }, 0);
    return () => clearTimeout(id);
  }, [mode]);

  useEffect(() => {
    if (!effectiveDate) return;
    let cancelled = false;
    async function load() {
      setLoading(true);
      setWakingUp(false);
      setError("");
      setEmptyMessage("");
      const onSlow = () => {
        if (!cancelled) setWakingUp(true);
      };
      try {
        if (mode === "flights") {
          const codeFor = (name: string) =>
            cities.find(
              (c) =>
                c.name.toLowerCase() === name.toLowerCase() ||
                c.code.toLowerCase() === name.toLowerCase()
            )?.code || name.slice(0, 3).toUpperCase();

          const params: Record<string, string> = {
            origin: codeFor(fromCity),
            destination: codeFor(toCity),
            date: effectiveDate,
            adults,
            cabin_class: cabinClass,
          };
          if (returnDate) params.return_date = returnDate;
          const res = await searchFlights(params, onSlow);
          if (!cancelled) {
            setFlights(res.results || []);
            setEmptyMessage(res.message || "");
          }
        } else if (mode === "trains") {
          const params: Record<string, string> = {
            origin: fromCity,
            destination: toCity,
            date: effectiveDate,
          };
          if (travelClassParam) params.travel_class = travelClassParam;
          const res = await searchTrains(params, onSlow);
          if (!cancelled) {
            setTrains(res.results || []);
            setEmptyMessage(res.message || "");
          }
        } else if (mode === "buses") {
          const params: Record<string, string> = {
            origin: fromCity,
            destination: toCity,
            date: effectiveDate,
          };
          if (busTypeParam) params.bus_type = busTypeParam;
          const res = await searchBuses(params, onSlow);
          if (!cancelled) {
            setBuses(res.results || []);
            setEmptyMessage(res.message || "");
          }
        } else {
          if (!effectiveCheckIn || !effectiveCheckOut) return;
          const res = await searchHotels(
            {
              city: hotelCity,
              check_in: effectiveCheckIn,
              check_out: effectiveCheckOut,
              guests: guestsParam,
            },
            onSlow
          );
          if (!cancelled) {
            setHotels(res.results || []);
            setEmptyMessage(res.message || "");
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load results.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
          setWakingUp(false);
        }
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [
    mode,
    fromCity,
    toCity,
    effectiveDate,
    returnDate,
    adults,
    cabinClass,
    travelClassParam,
    busTypeParam,
    hotelCity,
    effectiveCheckIn,
    effectiveCheckOut,
    guestsParam,
    cities,
  ]);

  const categoryOptions = useMemo(() => {
    if (mode === "flights") {
      return Array.from(new Set(flights.map((f) => f.airline)));
    }
    if (mode === "trains") {
      return Array.from(new Set(trains.map((t) => t.travel_class)));
    }
    return Array.from(new Set(buses.map((b) => b.bus_type)));
  }, [mode, flights, trains, buses]);

  const filteredFlights = useMemo(() => {
    const list = flights.filter((item) => {
      if (item.price > maxPrice) return false;
      if (!matchesTimeSlot(item.departs, timeSlots)) return false;
      if (stopsFilter === "0" && item.stops !== 0) return false;
      if (stopsFilter === "1+" && item.stops < 1) return false;
      if (
        selectedCategories.length > 0 &&
        !selectedCategories.includes(item.airline)
      ) {
        return false;
      }
      return true;
    });
    return [...list].sort((a, b) => {
      if (sortBy === "fastest") {
        return durationToMinutes(a.duration) - durationToMinutes(b.duration);
      }
      if (sortBy === "earliest") {
        return extractMinutes(a.departs) - extractMinutes(b.departs);
      }
      return a.price - b.price;
    });
  }, [flights, maxPrice, timeSlots, stopsFilter, selectedCategories, sortBy]);

  const filteredTrains = useMemo(() => {
    const list = trains.filter((item) => {
      if (item.price_inr !== null && item.price_inr > maxPrice) return false;
      if (!matchesTimeSlot(item.departs, timeSlots)) return false;
      if (
        selectedCategories.length > 0 &&
        !selectedCategories.includes(item.travel_class)
      ) {
        return false;
      }
      return true;
    });
    return [...list].sort((a, b) => {
      if (sortBy === "fastest") {
        return durationToMinutes(a.duration) - durationToMinutes(b.duration);
      }
      if (sortBy === "earliest") {
        return extractMinutes(a.departs) - extractMinutes(b.departs);
      }
      return (
        (a.price_inr ?? Number.MAX_SAFE_INTEGER) -
        (b.price_inr ?? Number.MAX_SAFE_INTEGER)
      );
    });
  }, [trains, maxPrice, timeSlots, selectedCategories, sortBy]);

  const filteredBuses = useMemo(() => {
    const list = buses.filter((item) => {
      if (item.price_inr > maxPrice) return false;
      if (!matchesTimeSlot(item.departs, timeSlots)) return false;
      if (
        selectedCategories.length > 0 &&
        !selectedCategories.includes(item.bus_type)
      ) {
        return false;
      }
      return true;
    });
    return [...list].sort((a, b) => {
      if (sortBy === "fastest") {
        return durationToMinutes(a.duration) - durationToMinutes(b.duration);
      }
      if (sortBy === "earliest") {
        return extractMinutes(a.departs) - extractMinutes(b.departs);
      }
      return a.price_inr - b.price_inr;
    });
  }, [buses, maxPrice, timeSlots, selectedCategories, sortBy]);

  const filteredHotels = useMemo(() => {
    const list = hotels.filter((item) => {
      if (item.price_per_night_inr > maxPrice) return false;
      if (minStars > 0 && item.stars < minStars) return false;
      if (freeCancelOnly && !item.free_cancellation) return false;
      if (
        selectedAmenities.length > 0 &&
        !selectedAmenities.every((am) =>
          item.amenities.map((x) => x.toLowerCase()).includes(am.toLowerCase())
        )
      ) {
        return false;
      }
      return true;
    });
    return [...list].sort((a, b) => {
      if (sortBy === "rating") return b.rating - a.rating;
      if (sortBy === "stars") return b.stars - a.stars;
      return a.price_per_night_inr - b.price_per_night_inr;
    });
  }, [hotels, maxPrice, minStars, freeCancelOnly, selectedAmenities, sortBy]);

  const toggleSlot = (slot: TimeSlot) => {
    setTimeSlots((prev) =>
      prev.includes(slot) ? prev.filter((item) => item !== slot) : [...prev, slot]
    );
  };

  const toggleCategory = (value: string) => {
    setSelectedCategories((prev) =>
      prev.includes(value)
        ? prev.filter((item) => item !== value)
        : [...prev, value]
    );
  };

  const toggleAmenity = (value: string) => {
    setSelectedAmenities((prev) =>
      prev.includes(value)
        ? prev.filter((item) => item !== value)
        : [...prev, value]
    );
  };

  const clearAllFilters = () => {
    setMaxPrice(mode === "flights" ? 25000 : mode === "hotels" ? 8000 : 3500);
    setTimeSlots([]);
    setStopsFilter("all");
    setSelectedCategories([]);
    setMinStars(0);
    setSelectedAmenities([]);
    setFreeCancelOnly(false);
  };

  const resultCount =
    mode === "flights"
      ? filteredFlights.length
      : mode === "trains"
      ? filteredTrains.length
      : mode === "buses"
      ? filteredBuses.length
      : filteredHotels.length;

  return (
    <div>
      <div className="bg-blue-950 py-5">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <SearchCard
            key={mode}
            compact
            initialMode={mode}
            initialFrom={fromCity}
            initialTo={toCity}
            initialDate={effectiveDate}
            initialReturnDate={returnDate}
            initialAdults={Number(adults) || 1}
            initialCabinClass={cabinClass}
            initialTravelClass={travelClassParam}
            initialBusType={busTypeParam}
            initialCity={hotelCity}
            initialCheckIn={effectiveCheckIn}
            initialCheckOut={effectiveCheckOut}
            initialGuests={Number(guestsParam) || 2}
          />
        </div>
      </div>

      <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <aside
            aria-label="Filters"
            className="space-y-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-3 lg:self-start"
          >
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h2 className="text-sm font-black uppercase tracking-wide text-slate-800">
                Filters
              </h2>
              <button
                type="button"
                onClick={clearAllFilters}
                className="text-xs font-bold text-orange-600 hover:underline"
              >
                Clear all
              </button>
            </div>

            <div>
              <div className="flex items-center justify-between text-sm font-bold text-slate-800">
                <label htmlFor="price-slider">Max Price</label>
                <span className="text-blue-800">{maxPrice}</span>
              </div>
              <input
                id="price-slider"
                type="range"
                min={mode === "flights" ? 50 : 300}
                max={mode === "flights" ? 25000 : mode === "hotels" ? 8000 : 3500}
                step={mode === "flights" ? 50 : 100}
                value={maxPrice}
                onChange={(e) => setMaxPrice(Number(e.target.value))}
                className="mt-2 w-full accent-blue-800"
              />
            </div>

            {mode === "hotels" ? (
              <>
                <div>
                  <h3 className="text-sm font-bold text-slate-800">Min Stars</h3>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {[0, 3, 4, 5].map((st) => (
                      <button
                        key={st}
                        type="button"
                        onClick={() => setMinStars(st)}
                        className={`rounded-lg border px-3 py-1.5 text-xs font-bold ${
                          minStars === st
                            ? "border-blue-800 bg-blue-50 text-blue-800"
                            : "border-slate-200 text-slate-600"
                        }`}
                      >
                        {st === 0 ? "Any" : `${st}★+`}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <h3 className="text-sm font-bold text-slate-800">Amenities</h3>
                  <div className="mt-2 space-y-2">
                    {["wifi", "breakfast", "pool", "parking", "AC"].map((am) => (
                      <label
                        key={am}
                        className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700"
                      >
                        <input
                          type="checkbox"
                          checked={selectedAmenities.includes(am)}
                          onChange={() => toggleAmenity(am)}
                          className="accent-blue-800"
                        />
                        <span className="capitalize">{am}</span>
                      </label>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="flex cursor-pointer items-center gap-2 text-xs font-bold text-slate-800">
                    <input
                      type="checkbox"
                      checked={freeCancelOnly}
                      onChange={(e) => setFreeCancelOnly(e.target.checked)}
                      className="accent-blue-800"
                    />
                    <span>Free Cancellation</span>
                  </label>
                </div>
              </>
            ) : (
              <>
                <div>
                  <h3 className="text-sm font-bold text-slate-800">
                    Departure Time
                  </h3>
                  <div className="mt-2 grid grid-cols-2 gap-2">
                    {(
                      [
                        ["morning", "Morning (5 AM - 12 PM)"],
                        ["afternoon", "Afternoon (12 - 5 PM)"],
                        ["evening", "Evening (5 - 9 PM)"],
                        ["night", "Night (9 PM - 5 AM)"],
                      ] as [TimeSlot, string][]
                    ).map(([slot, label]) => {
                      const active = timeSlots.includes(slot);
                      return (
                        <button
                          key={slot}
                          type="button"
                          onClick={() => toggleSlot(slot)}
                          className={`rounded-lg border px-2.5 py-2 text-xs font-bold transition ${
                            active
                              ? "border-blue-800 bg-blue-50 text-blue-800"
                              : "border-slate-200 text-slate-600 hover:bg-slate-50"
                          }`}
                        >
                          {label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {mode === "flights" && (
                  <div>
                    <h3 className="text-sm font-bold text-slate-800">Stops</h3>
                    <div className="mt-2 flex gap-2">
                      {(["all", "0", "1+"] as const).map((val) => (
                        <button
                          key={val}
                          type="button"
                          onClick={() => setStopsFilter(val)}
                          className={`rounded-lg border px-3 py-1.5 text-xs font-bold ${
                            stopsFilter === val
                              ? "border-blue-800 bg-blue-50 text-blue-800"
                              : "border-slate-200 text-slate-600"
                          }`}
                        >
                          {val === "all"
                            ? "Any"
                            : val === "0"
                            ? "Non-stop"
                            : "1+ Stops"}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {categoryOptions.length > 0 && (
                  <div>
                    <h3 className="text-sm font-bold text-slate-800">
                      {mode === "flights"
                        ? "Airlines"
                        : mode === "trains"
                        ? "Train Class"
                        : "Bus Type"}
                    </h3>
                    <div className="mt-2 space-y-2">
                      {categoryOptions.map((opt) => (
                        <label
                          key={opt}
                          className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700"
                        >
                          <input
                            type="checkbox"
                            checked={selectedCategories.includes(opt)}
                            onChange={() => toggleCategory(opt)}
                            className="accent-blue-800"
                          />
                          <span>{opt}</span>
                        </label>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </aside>

          <section className="space-y-4 lg:col-span-9">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs font-bold text-amber-900">
              <span>
                {mode === "flights"
                  ? "Flight data is from Duffel test mode"
                  : "Sample data"}
              </span>
              <span>{resultCount} options found</span>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-bold uppercase text-slate-500">
                Sort by:
              </span>
              {(
                mode === "hotels"
                  ? ([
                      ["cheapest", "Cheapest"],
                      ["rating", "Top Rated"],
                      ["stars", "Stars"],
                    ] as [SortBy, string][])
                  : ([
                      ["cheapest", "Cheapest"],
                      ["fastest", "Fastest"],
                      ["earliest", "Earliest"],
                    ] as [SortBy, string][])
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setSortBy(key)}
                  className={`rounded-full px-4 py-1.5 text-xs font-bold transition ${
                    sortBy === key
                      ? "bg-blue-900 text-white"
                      : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            {loading && (
              <div className="space-y-3" aria-label="Loading results">
                {wakingUp && (
                  <p className="rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-xs font-semibold text-blue-900">
                    Waking up the server, this can take up to a minute...
                  </p>
                )}
                {[1, 2, 3].map((n) => (
                  <div
                    key={n}
                    className="h-28 animate-pulse rounded-2xl border border-slate-200 bg-white p-5"
                  >
                    <div className="h-4 w-1/3 rounded bg-slate-200" />
                    <div className="mt-4 h-4 w-2/3 rounded bg-slate-100" />
                  </div>
                ))}
              </div>
            )}

            {!loading && error && (
              <div
                role="alert"
                className="rounded-2xl border border-red-200 bg-red-50 p-6 text-sm font-medium text-red-700"
              >
                {error}
              </div>
            )}

            {!loading && !error && resultCount === 0 && (
              <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center">
                <p className="text-base font-bold text-slate-800">
                  {emptyMessage || "No options found."}
                </p>
                <p className="mt-1 text-sm text-slate-500">
                  Try resetting filters or picking a different date.
                </p>
              </div>
            )}

            {!loading &&
              !error &&
              mode === "flights" &&
              filteredFlights.map((flight) => (
                <article
                  key={flight.offer_id}
                  className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center"
                >
                  <div>
                    <h3 className="text-base font-bold text-slate-900">
                      {flight.airline}
                    </h3>
                    <p className="mt-1 text-sm font-semibold text-slate-700">
                      {formatLocalTime(flight.departs)} →{" "}
                      {formatLocalTime(flight.arrives)}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      Duration: {formatDuration(flight.duration)} •{" "}
                      {flight.stops === 0
                        ? "Non-stop"
                        : `${flight.stops} stop(s)`}
                    </p>
                  </div>

                  <div className="flex items-center justify-between gap-4 sm:flex-col sm:items-end">
                    <p className="text-xl font-black text-blue-900">
                      {formatPrice(flight.price, flight.currency)}
                    </p>
                    <button
                      type="button"
                      onClick={() => setBookingFlight(flight)}
                      className="rounded-xl bg-orange-500 px-5 py-2 text-xs font-bold text-white transition hover:bg-orange-600"
                    >
                      Book (demo)
                    </button>
                  </div>
                </article>
              ))}

            {!loading &&
              !error &&
              mode === "trains" &&
              filteredTrains.map((train, idx) => (
                <article
                  key={train.id || `${train.train_no}-${idx}`}
                  className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center"
                >
                  <div>
                    <h3 className="text-base font-bold text-slate-900">
                      {train.train_name}{" "}
                      <span className="text-sm font-medium text-slate-500">
                        #{train.train_no}
                      </span>
                    </h3>
                    <p className="mt-1 text-sm font-semibold text-slate-700">
                      {formatLocalTime(train.departs)} →{" "}
                      {formatLocalTime(train.arrives)} ({train.duration})
                    </p>
                    <span className="mt-2 inline-block rounded-md bg-blue-50 px-2.5 py-0.5 text-xs font-bold text-blue-800">
                      Class: {train.travel_class}
                    </span>
                  </div>

                  <div className="flex items-center justify-between gap-4 sm:flex-col sm:items-end">
                    <p className="text-xl font-black text-blue-900">
                      {formatPrice(train.price_inr, "INR")}
                    </p>
                    <a
                      href={train.book_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="rounded-xl bg-orange-500 px-5 py-2 text-xs font-bold text-white transition hover:bg-orange-600"
                    >
                      Book on IRCTC ↗
                    </a>
                  </div>
                </article>
              ))}

            {!loading &&
              !error &&
              mode === "buses" &&
              filteredBuses.map((bus, idx) => (
                <article
                  key={bus.id || `${bus.operator}-${idx}`}
                  className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center"
                >
                  <div>
                    <h3 className="text-base font-bold text-slate-900">
                      {bus.operator}
                    </h3>
                    <p className="mt-1 text-sm font-semibold text-slate-700">
                      {formatLocalTime(bus.departs)} →{" "}
                      {formatLocalTime(bus.arrives)} ({bus.duration})
                    </p>
                    <span className="mt-2 inline-block rounded-md bg-orange-50 px-2.5 py-0.5 text-xs font-bold text-orange-700">
                      {bus.bus_type}
                    </span>
                  </div>

                  <div className="flex items-center justify-between gap-4 sm:flex-col sm:items-end">
                    <p className="text-xl font-black text-blue-900">
                      {formatPrice(bus.price_inr, "INR")}
                    </p>
                    <a
                      href={bus.book_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="rounded-xl bg-orange-500 px-5 py-2 text-xs font-bold text-white transition hover:bg-orange-600"
                    >
                      Book on redBus ↗
                    </a>
                  </div>
                </article>
              ))}

            {!loading &&
              !error &&
              mode === "hotels" &&
              filteredHotels.map((hotel, idx) => (
                <article
                  key={hotel.id || `${hotel.name}-${idx}`}
                  className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-bold text-slate-900">
                        {hotel.name}
                      </h3>
                      <span className="rounded bg-amber-50 px-2 py-0.5 text-xs font-bold text-amber-800">
                        {hotel.stars}★
                      </span>
                      <span className="rounded bg-blue-50 px-2 py-0.5 text-xs font-bold text-blue-800">
                        Rating {hotel.rating}
                      </span>
                      {hotel.free_cancellation && (
                        <span className="rounded bg-emerald-50 px-2 py-0.5 text-xs font-bold text-emerald-700">
                          Free cancellation
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-sm font-semibold text-slate-600">
                      {hotel.area}, {hotel.city}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      Amenities: {hotel.amenities.join(", ")}
                    </p>
                  </div>

                  <div className="flex items-center justify-between gap-4 sm:flex-col sm:items-end">
                    <div className="text-right">
                      <p className="text-xl font-black text-blue-900">
                        {formatPrice(hotel.price_per_night_inr, "INR")}
                        <span className="text-xs font-semibold text-slate-500">
                          /night
                        </span>
                      </p>
                      {hotel.total_price_inr ? (
                        <p className="text-xs font-semibold text-slate-600">
                          Total ({hotel.nights} nights):{" "}
                          {formatPrice(hotel.total_price_inr, "INR")}
                        </p>
                      ) : null}
                    </div>
                    <button
                      type="button"
                      onClick={() => setBookingHotel(hotel)}
                      className="rounded-xl bg-orange-500 px-5 py-2 text-xs font-bold text-white transition hover:bg-orange-600"
                    >
                      Book (demo)
                    </button>
                  </div>
                </article>
              ))}
          </section>
        </div>
      </div>

      <BookingModal
        flight={bookingFlight}
        hotel={bookingHotel}
        checkIn={effectiveCheckIn}
        checkOut={effectiveCheckOut}
        guests={Number(guestsParam) || 1}
        onClose={() => {
          setBookingFlight(null);
          setBookingHotel(null);
        }}
      />
    </div>
  );
}

export default function ResultsPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-6xl p-8 text-sm text-slate-500">
          Loading results...
        </div>
      }
    >
      <ResultsContent />
    </Suspense>
  );
}
