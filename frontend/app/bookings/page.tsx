"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { fetchBookings, formatPrice } from "@/lib/api";
import type { BookingRecord } from "@/lib/types";

export default function MyBookingsPage() {
  const [bookings, setBookings] = useState<BookingRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchBookings()
      .then(setBookings)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Bookings load nahi ho payi.")
      )
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-black text-slate-900">My Bookings</h1>
          <p className="text-xs text-slate-500">
            Sirf test/demo bookings dikhayi ja rahi hain (koi personal data store nahi hota).
          </p>
        </div>
        <Link
          href="/"
          className="rounded-xl bg-blue-900 px-4 py-2 text-xs font-bold text-white hover:bg-blue-800"
        >
          New Search
        </Link>
      </div>

      {loading && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-500">
          Bookings load ho rahi hain...
        </div>
      )}

      {!loading && error && (
        <div
          role="alert"
          className="rounded-2xl border border-red-200 bg-red-50 p-6 text-sm text-red-700"
        >
          {error}
        </div>
      )}

      {!loading && !error && bookings.length === 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center">
          <p className="text-base font-bold text-slate-800">
            Abhi koi demo/test booking nahi hai.
          </p>
          <p className="mt-1 text-sm text-slate-500">
            Flight ya Hotel search karke &quot;Book (demo)&quot; try karein.
          </p>
        </div>
      )}

      {!loading && !error && bookings.length > 0 && (
        <div className="space-y-4">
          {bookings.map((item) => (
            <article
              key={`${item.booking_id}-${item.created_at}`}
              className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-black uppercase text-amber-800">
                    {item.status}
                  </span>
                  <span className="font-mono text-xs font-bold text-slate-500">
                    {item.booking_id}
                  </span>
                </div>
                <h2 className="mt-1 text-base font-bold text-slate-900">
                  {item.type === "flight"
                    ? `Flight Test Order (${item.offer_id || ""})`
                    : `${item.hotel_name || "Hotel"} (${item.city || ""})`}
                </h2>
                {item.type === "hotel" && (
                  <p className="mt-1 text-xs text-slate-600">
                    {item.check_in} → {item.check_out} • {item.nights} nights •{" "}
                    {item.guests} guest(s)
                  </p>
                )}
              </div>

              <div className="text-right">
                <p className="text-lg font-black text-blue-900">
                  {formatPrice(
                    Number(item.total_amount ?? item.total_price_inr ?? 0),
                    item.currency || "INR"
                  )}
                </p>
                <p className="text-[11px] text-slate-400">
                  {item.created_at.slice(0, 10)}
                </p>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
