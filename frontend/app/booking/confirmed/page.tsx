"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2 } from "lucide-react";
import { formatPrice } from "@/lib/api";

function ConfirmedContent() {
  const params = useSearchParams();
  const bookingId = params.get("id") || "N/A";
  const type = params.get("type") || "hotel";
  const status = params.get("status") || "DEMO";
  const amountRaw = params.get("amount");
  const currency = params.get("currency") || "INR";
  const title = params.get("title") || "Safar AI Booking";

  const amount = amountRaw ? Number(amountRaw) : null;

  return (
    <div className="mx-auto max-w-xl px-4 py-12 sm:px-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-lg">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
          <CheckCircle2 className="h-8 w-8" aria-hidden="true" />
        </div>

        <span className="mt-4 inline-block rounded-full bg-amber-100 px-3 py-1 text-xs font-black uppercase text-amber-800">
          {status}
        </span>

        <h1 className="mt-3 text-2xl font-black text-slate-900">
          {type === "flight" ? "Flight Test Order Confirmed" : "Hotel Demo Booking Confirmed"}
        </h1>

        <p className="mt-2 text-sm text-slate-600">{title}</p>

        <div className="mt-6 rounded-xl bg-slate-50 p-4 text-sm">
          <div className="flex justify-between py-1">
            <span className="text-slate-500">Booking Reference</span>
            <span className="font-mono font-bold text-slate-900">{bookingId}</span>
          </div>
          <div className="flex justify-between py-1">
            <span className="text-slate-500">Total Paid (Demo)</span>
            <span className="font-bold text-blue-900">
              {formatPrice(amount, currency)}
            </span>
          </div>
        </div>

        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link
            href="/bookings"
            className="rounded-xl bg-blue-900 px-5 py-2.5 text-xs font-bold text-white transition hover:bg-blue-800"
          >
            My Bookings dekho
          </Link>
          <Link
            href="/"
            className="rounded-xl border border-slate-200 px-5 py-2.5 text-xs font-bold text-slate-700 transition hover:bg-slate-50"
          >
            Back to Search
          </Link>
        </div>
      </div>
    </div>
  );
}

export default function BookingConfirmedPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-xl p-8 text-center text-sm text-slate-500">
          Loading confirmation...
        </div>
      }
    >
      <ConfirmedContent />
    </Suspense>
  );
}
