import {
  formatDuration,
  formatHeldUntil,
  formatLocalTime,
  formatPrice,
} from "@/lib/api";
import type {
  BusResult,
  ChatResultItem,
  FlightResult,
  HotelResult,
  TrainResult,
  TravelMode,
} from "@/lib/types";

interface ResultCardProps {
  mode: TravelMode;
  item: FlightResult | TrainResult | BusResult | HotelResult | ChatResultItem;
  compact?: boolean;
  onBookFlight?: (flight: FlightResult) => void;
  onBookHotel?: (hotel: HotelResult) => void;
}

function availabilityBadgeClass(status: string): string {
  const upper = status.toUpperCase();
  if (upper.startsWith("AVL")) return "bg-emerald-50 text-emerald-700 border-emerald-200";
  if (upper.startsWith("RAC")) return "bg-amber-50 text-amber-800 border-amber-200";
  if (upper.startsWith("WL")) return "bg-orange-50 text-orange-700 border-orange-200";
  return "bg-red-50 text-red-700 border-red-200";
}

export function ResultCard({
  mode,
  item,
  compact = false,
  onBookFlight,
  onBookHotel,
}: ResultCardProps) {
  const pad = compact ? "p-3" : "p-5";

  if (mode === "flights") {
    const flight = item as FlightResult;
    const heldText = formatHeldUntil(flight.expires_at);
    const availText =
      flight.seats_available !== null && flight.seats_available !== undefined
        ? `${flight.seats_available} seats left`
        : "Available";

    return (
      <article
        className={`flex flex-col justify-between gap-3 rounded-2xl border border-slate-200 bg-white ${pad} shadow-sm sm:flex-row sm:items-center`}
      >
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className={`${compact ? "text-xs" : "text-base"} font-bold text-slate-900`}>
              {flight.airline}
            </h3>
            <span className="rounded bg-emerald-50 px-2 py-0.5 text-[11px] font-bold text-emerald-700">
              {availText}
            </span>
          </div>
          <p className={`mt-1 ${compact ? "text-xs" : "text-sm"} font-semibold text-slate-700`}>
            {formatLocalTime(flight.departs)} → {formatLocalTime(flight.arrives)}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Duration: {formatDuration(flight.duration)} •{" "}
            {flight.stops === 0 ? "Non-stop" : `${flight.stops} stop(s)`}
            {heldText ? ` • ${heldText}` : ""}
          </p>
        </div>

        <div className="flex items-center justify-between gap-3 sm:flex-col sm:items-end">
          <div className="text-right">
            <p className={`${compact ? "text-sm" : "text-xl"} font-black text-blue-900`}>
              {formatPrice(flight.price, flight.currency)}
            </p>
            {flight.approx_inr ? (
              <p className="text-[11px] font-semibold text-slate-500">
                ≈ {formatPrice(flight.approx_inr, "INR")} (approx.)
              </p>
            ) : null}
          </div>
          {onBookFlight && (
            <button
              type="button"
              onClick={() => onBookFlight(flight)}
              className="rounded-xl bg-orange-500 px-4 py-2 text-xs font-bold text-white transition hover:bg-orange-600"
            >
              Book (demo)
            </button>
          )}
        </div>
      </article>
    );
  }

  if (mode === "trains") {
    const train = item as TrainResult;
    const classEntries = train.classes ? Object.entries(train.classes) : [];
    const allSoldOut =
      classEntries.length > 0
        ? classEntries.every(([, info]) => info.availability_status === "SOLD OUT")
        : train.availability_status === "SOLD OUT";

    return (
      <article
        className={`flex flex-col justify-between gap-3 rounded-2xl border border-slate-200 bg-white ${pad} shadow-sm sm:flex-row sm:items-center`}
      >
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className={`${compact ? "text-xs" : "text-base"} font-bold text-slate-900`}>
              {train.train_name}{" "}
              {train.train_no ? (
                <span className="text-xs font-medium text-slate-500">
                  #{train.train_no}
                </span>
              ) : null}
            </h3>
            {allSoldOut && (
              <span className="rounded bg-red-100 px-2 py-0.5 text-[11px] font-bold text-red-700">
                Sold out
              </span>
            )}
          </div>
          <p className={`mt-1 ${compact ? "text-xs" : "text-sm"} font-semibold text-slate-700`}>
            {formatLocalTime(train.departs)} → {formatLocalTime(train.arrives)}{" "}
            {train.duration ? `(${train.duration})` : ""}
          </p>

          {classEntries.length > 0 ? (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {classEntries.map(([cls, info]) => (
                <span
                  key={cls}
                  className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-bold ${availabilityBadgeClass(
                    info.availability_status
                  )}`}
                >
                  <span>{cls}</span>
                  <span>{formatPrice(info.price_inr, "INR")}</span>
                  <span>• {info.availability_status}</span>
                </span>
              ))}
            </div>
          ) : (
            <span
              className={`mt-2 inline-block rounded-md border px-2 py-0.5 text-[11px] font-bold ${availabilityBadgeClass(
                train.availability_status || "AVL"
              )}`}
            >
              {train.travel_class || "SL"}
              {train.availability_status ? ` • ${train.availability_status}` : ""}
            </span>
          )}
        </div>

        <div className="flex items-center justify-between gap-3 sm:flex-col sm:items-end">
          <p className={`${compact ? "text-sm" : "text-xl"} font-black text-blue-900`}>
            {formatPrice(train.price_inr, "INR")}
          </p>
          {train.book_url && (
            <a
              href={train.book_url}
              target="_blank"
              rel="noopener noreferrer"
              className="rounded-xl bg-orange-500 px-4 py-2 text-xs font-bold text-white transition hover:bg-orange-600"
            >
              Book on IRCTC ↗
            </a>
          )}
        </div>
      </article>
    );
  }

  if (mode === "buses") {
    const bus = item as BusResult;
    const seatsLeft = bus.seats_left;
    const soldOut = seatsLeft === 0;

    return (
      <article
        className={`flex flex-col justify-between gap-3 rounded-2xl border border-slate-200 bg-white ${pad} shadow-sm sm:flex-row sm:items-center`}
      >
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className={`${compact ? "text-xs" : "text-base"} font-bold text-slate-900`}>
              {bus.operator}
            </h3>
            {soldOut ? (
              <span className="rounded bg-red-100 px-2 py-0.5 text-[11px] font-bold text-red-700">
                Sold out
              </span>
            ) : seatsLeft !== undefined ? (
              <span
                className={`rounded px-2 py-0.5 text-[11px] font-bold ${
                  seatsLeft <= 5
                    ? "bg-red-50 text-red-700"
                    : "bg-emerald-50 text-emerald-700"
                }`}
              >
                {seatsLeft} seats left
              </span>
            ) : null}
          </div>
          <p className={`mt-1 ${compact ? "text-xs" : "text-sm"} font-semibold text-slate-700`}>
            {formatLocalTime(bus.departs)} → {formatLocalTime(bus.arrives)}{" "}
            {bus.duration ? `(${bus.duration})` : ""}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {bus.bus_type}
            {bus.boarding_point ? ` • Boarding: ${bus.boarding_point}` : ""}
          </p>
        </div>

        <div className="flex items-center justify-between gap-3 sm:flex-col sm:items-end">
          <p className={`${compact ? "text-sm" : "text-xl"} font-black text-blue-900`}>
            {formatPrice(bus.price_inr, "INR")}
          </p>
          {soldOut ? (
            <button
              type="button"
              disabled
              className="cursor-not-allowed rounded-xl bg-slate-200 px-4 py-2 text-xs font-bold text-slate-500"
            >
              Sold out
            </button>
          ) : (
            bus.book_url && (
              <a
                href={bus.book_url}
                target="_blank"
                rel="noopener noreferrer"
                className="rounded-xl bg-orange-500 px-4 py-2 text-xs font-bold text-white transition hover:bg-orange-600"
              >
                Book on redBus ↗
              </a>
            )
          )}
        </div>
      </article>
    );
  }

  const hotel = item as HotelResult;
  const roomsLeft = hotel.rooms_left;
  const hotelSoldOut = roomsLeft === 0;

  return (
    <article
      className={`flex flex-col justify-between gap-3 rounded-2xl border border-slate-200 bg-white ${pad} shadow-sm sm:flex-row sm:items-center`}
    >
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className={`${compact ? "text-xs" : "text-base"} font-bold text-slate-900`}>
            {hotel.name}
          </h3>
          <span className="rounded bg-amber-50 px-2 py-0.5 text-[11px] font-bold text-amber-800">
            {hotel.stars}★
          </span>
          <span className="rounded bg-blue-50 px-2 py-0.5 text-[11px] font-bold text-blue-800">
            Rating {hotel.rating}
          </span>
          {hotel.free_cancellation && (
            <span className="rounded bg-emerald-50 px-2 py-0.5 text-[11px] font-bold text-emerald-700">
              Free cancellation
            </span>
          )}
          {hotelSoldOut ? (
            <span className="rounded bg-red-100 px-2 py-0.5 text-[11px] font-bold text-red-700">
              Sold out
            </span>
          ) : roomsLeft !== undefined ? (
            <span
              className={`rounded px-2 py-0.5 text-[11px] font-bold ${
                roomsLeft <= 3
                  ? "bg-red-50 text-red-700"
                  : "bg-emerald-50 text-emerald-700"
              }`}
            >
              {roomsLeft} rooms left
            </span>
          ) : null}
        </div>
        <p className="mt-1 text-xs font-semibold text-slate-600">
          {hotel.area}
          {hotel.city ? `, ${hotel.city}` : ""}
        </p>
        {hotel.amenities?.length ? (
          <p className="mt-1 text-xs text-slate-500">
            Amenities: {hotel.amenities.join(", ")}
          </p>
        ) : null}
      </div>

      <div className="flex items-center justify-between gap-3 sm:flex-col sm:items-end">
        <div className="text-right">
          <p className={`${compact ? "text-sm" : "text-xl"} font-black text-blue-900`}>
            {formatPrice(hotel.price_per_night_inr, "INR")}
            <span className="text-xs font-semibold text-slate-500">/night</span>
          </p>
          {hotel.total_price_inr ? (
            <p className="text-[11px] font-semibold text-slate-600">
              Total ({hotel.nights || 1} nights):{" "}
              {formatPrice(hotel.total_price_inr, "INR")}
            </p>
          ) : null}
        </div>
        {onBookHotel && (
          <button
            type="button"
            disabled={hotelSoldOut}
            onClick={() => onBookHotel(hotel)}
            className={`rounded-xl px-4 py-2 text-xs font-bold transition ${
              hotelSoldOut
                ? "cursor-not-allowed bg-slate-200 text-slate-500"
                : "bg-orange-500 text-white hover:bg-orange-600"
            }`}
          >
            {hotelSoldOut ? "Sold out" : "Book (demo)"}
          </button>
        )}
      </div>
    </article>
  );
}
