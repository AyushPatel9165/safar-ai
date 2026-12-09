"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { X } from "lucide-react";
import { bookFlight, bookHotel, formatPrice } from "@/lib/api";
import type { FlightResult, HotelResult } from "@/lib/types";

interface BookingModalProps {
  flight?: FlightResult | null;
  hotel?: HotelResult | null;
  checkIn?: string;
  checkOut?: string;
  guests?: number;
  onClose: () => void;
}

export function BookingModal({
  flight,
  hotel,
  checkIn = "",
  checkOut = "",
  guests = 1,
  onClose,
}: BookingModalProps) {
  const router = useRouter();
  const [givenName, setGivenName] = useState("");
  const [familyName, setFamilyName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("+919876543210");
  const [bornOn, setBornOn] = useState("1995-01-15");
  const [confirmed, setConfirmed] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (!flight && !hotel) return null;

  const isFlight = Boolean(flight);
  const summaryTitle = isFlight
    ? `${flight!.airline} (${flight!.stops === 0 ? "Non-stop" : `${flight!.stops} stop`})`
    : `${hotel!.name} (${hotel!.area}, ${hotel!.city})`;

  const summaryPrice = isFlight
    ? formatPrice(flight!.price, flight!.currency)
    : formatPrice(hotel!.total_price_inr ?? hotel!.price_per_night_inr, "INR");

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!confirmed) {
      setError("Kripya test/demo booking confirm karein.");
      return;
    }
    if (isFlight && (!givenName.trim() || !familyName.trim() || !email.trim())) {
      setError("First name, Last name aur Email zaroori hain.");
      return;
    }
    setError("");
    setSubmitting(true);
    try {
      const record = isFlight
        ? await bookFlight({
            offer_id: flight!.offer_id,
            given_name: givenName.trim(),
            family_name: familyName.trim(),
            email: email.trim(),
            phone_number: phone.trim(),
            born_on: bornOn,
            confirmed: true,
            pay_demo: true,
          })
        : await bookHotel({
            hotel_id: hotel!.id || "",
            check_in: checkIn,
            check_out: checkOut,
            guests,
            confirmed: true,
            pay_demo: true,
          });

      const params = new URLSearchParams({
        id: record.booking_id,
        type: record.type,
        status: record.status,
        amount: String(record.total_amount ?? record.total_price_inr ?? ""),
        currency: record.currency || "INR",
        title: summaryTitle,
      });
      onClose();
      router.push(`/booking/confirmed?${params.toString()}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Booking fail ho gayi.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Demo Booking Form"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4"
    >
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <span className="inline-block rounded bg-amber-100 px-2 py-0.5 text-[10px] font-black uppercase text-amber-800">
              {isFlight ? "TEST BOOKING" : "DEMO"}
            </span>
            <h2 className="mt-1 text-lg font-black text-slate-900">
              {isFlight ? "Flight Test Booking" : "Hotel Demo Booking"}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-4 rounded-xl bg-blue-50 p-3 text-sm">
          <p className="font-bold text-slate-900">{summaryTitle}</p>
          {!isFlight && (
            <p className="mt-0.5 text-xs text-slate-600">
              {checkIn} → {checkOut} ({hotel?.nights || 1} nights, {guests} guest)
            </p>
          )}
          <p className="mt-1 font-black text-blue-900">Total: {summaryPrice}</p>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-bold text-slate-600">
                First Name
              </label>
              <input
                type="text"
                required={isFlight}
                value={givenName}
                onChange={(e) => setGivenName(e.target.value)}
                placeholder="Aarav"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold text-slate-600">
                Last Name
              </label>
              <input
                type="text"
                required={isFlight}
                value={familyName}
                onChange={(e) => setFamilyName(e.target.value)}
                placeholder="Sharma"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold text-slate-600">
              Email
            </label>
            <input
              type="email"
              required={isFlight}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@example.com"
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-bold text-slate-600">
                Phone
              </label>
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            {isFlight && (
              <div>
                <label className="mb-1 block text-xs font-bold text-slate-600">
                  Date of Birth
                </label>
                <input
                  type="date"
                  required
                  value={bornOn}
                  onChange={(e) => setBornOn(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            )}
          </div>

          <label className="flex cursor-pointer items-center gap-2 pt-1 text-xs font-semibold text-slate-700">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
              className="accent-blue-900"
            />
            <span>
              Main confirm karta hoon (sirf test/demo booking, koi asli payment nahi)
            </span>
          </label>

          {error && (
            <p role="alert" className="text-xs font-bold text-red-600">
              {error}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-bold text-slate-600 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-orange-500 px-5 py-2 text-xs font-black uppercase text-white transition hover:bg-orange-600 disabled:opacity-50"
            >
              {submitting ? "Processing..." : "Pay (demo)"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
