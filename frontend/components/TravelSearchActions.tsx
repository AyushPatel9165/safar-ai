"use client";

import { useState } from "react";
import type { ProviderSearchLink, TravelSearchDetails } from "@/lib/types";

interface TravelSearchActionsProps {
  search: Pick<
    TravelSearchDetails,
    | "origin"
    | "destination"
    | "date"
    | "mode"
    | "providers"
    | "providers_group"
    | "copy_text"
  >;
  compact?: boolean;
}

function formatTripDate(value: string | null): string {
  if (!value) return "";
  const parsed = new Date(`${value}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
  });
}

function providerButtonText(link: ProviderSearchLink): string {
  if (link.provider === "google_flights") return "Google Flights kholen";
  if (link.prefilled) return `${link.label} par search`;
  return `${link.label} kholen (details bharen)`;
}

function displayProviderLink(
  link: ProviderSearchLink,
  mode: "buses" | "trains" | "flights",
  search: Pick<TravelSearchDetails, "origin" | "destination" | "date">,
): ProviderSearchLink {
  const todayIso = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
  }).format(new Date());
  const isFutureOrToday = Boolean(search.date) && String(search.date) >= todayIso;
  if (mode === "flights" && link.provider === "indigo") {
    return {
      ...link,
      url: "https://www.goindigo.in/",
      prefilled: false,
      note:
        link.note ||
        "Is exact route/date ke liye verified pre-filled link available nahi hai. Official IndiGo page khulega aur details manually bharni hongi.",
    };
  }
  if (mode === "flights" && link.provider === "google_flights") {
    if (link.prefilled && isFutureOrToday) {
      return {
        ...link,
        note: link.note || "Google Flights pe one-way search pre-filled hai.",
      };
    }
    return {
      ...link,
      url: "https://www.google.com/travel/flights",
      prefilled: false,
      note: isFutureOrToday
        ? "Airport code match nahi hua. Google Flights khulega — cities manually select karein."
        : "Pichhli date hai. Official page pe aaj ya future date select karein.",
    };
  }
  const isBhopalIndore =
    search.origin?.trim().toLowerCase() === "bhopal" &&
    search.destination?.trim().toLowerCase() === "indore";
  const verifiedBusScope =
    mode === "buses" &&
    isBhopalIndore &&
    isFutureOrToday &&
    (link.provider === "abhibus" || link.provider === "redbus");
  const prefilled = link.prefilled && verifiedBusScope;
  if (prefilled) return link;

  const url =
    link.provider === "abhibus"
      ? "https://www.abhibus.com/"
      : link.provider === "redbus"
        ? "https://www.redbus.in/"
        : "https://www.irctc.co.in/nget/train-search";
  const note =
    link.provider === "irctc"
      ? "Is exact route/date ke liye verified pre-filled link available nahi hai. " +
        "Official provider page khulega aur details manually bharni hongi."
      : isBhopalIndore && Boolean(search.date) && !isFutureOrToday
        ? "Pichhli date hai. Official page pe aaj ya future date select karein."
        : "Verified pre-filled links Bhopal → Indore ke liye future travel dates par available hain. " +
          "Past date ya baaki routes par official page khulega aur details manually bharni hongi.";
  return { ...link, url, prefilled: false, note };
}

export function TravelSearchActions({
  search,
  compact = false,
}: TravelSearchActionsProps) {
  const [copyStatus, setCopyStatus] = useState("");
  const route =
    search.origin && search.destination
      ? `${search.origin} → ${search.destination}`
      : [search.origin, search.destination].filter(Boolean).join(" → ");
  const date = formatTripDate(search.date);
  const summary = [
    route,
    date,
    search.mode === "buses"
      ? "Bus"
      : search.mode === "trains"
        ? "Train"
        : search.mode === "flights"
          ? "Flight"
          : search.providers_group?.length === 3
            ? "Bus + Train + Flight"
            : search.providers_group?.length === 2
              ? "Bus + Train"
              : "",
  ]
    .filter(Boolean)
    .join(" | ");
  const providerGroups = search.providers_group?.length
    ? search.providers_group
    : search.providers.length
      ? [{ mode: search.mode ?? "buses", providers: search.providers }]
      : [];
  const displayGroups = providerGroups.map((group) => {
    const providers = group.providers.map((link) =>
      displayProviderLink(link, group.mode, search),
    );
    return {
      ...group,
      providers,
      notes: [...new Map(providers.map((link) => [link.note, link])).values()],
    };
  });

  const copyTrip = async () => {
    try {
      const linkCopyText =
        search.providers.length === 1 ? search.providers[0].copy_text : "";
      await navigator.clipboard.writeText(linkCopyText || search.copy_text);
      setCopyStatus("Trip details copied.");
    } catch {
      setCopyStatus("Could not copy trip details. Please copy the summary manually.");
    }
  };

  if (!summary && search.providers.length === 0) return null;

  return (
    <section
      aria-label="Official travel provider links"
      className={`rounded-xl border border-blue-100 bg-blue-50 ${
        compact ? "mt-2 p-2.5" : "p-4"
      }`}
    >
      {summary && (
        <p className={`${compact ? "text-xs" : "text-sm"} font-bold text-slate-900`}>
          {summary}
        </p>
      )}
      {providerGroups.length > 0 && (
        <div className="mt-2 space-y-3">
          {displayGroups.map((group) => (
            <div key={group.mode}>
              {displayGroups.length > 1 && (
                <p className="mb-1 text-xs font-bold text-slate-800">
                  {group.mode === "buses"
                    ? "Bus providers"
                    : group.mode === "flights"
                      ? "Flight providers"
                      : "Train providers"}
                </p>
              )}
              <div className="flex flex-wrap items-center gap-2">
                {group.providers.map((link) => (
                  <a
                    key={link.provider}
                    href={link.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="rounded-lg bg-blue-900 px-3 py-2 text-xs font-bold text-white transition hover:bg-blue-800"
                  >
                    {providerButtonText(link)} ↗
                  </a>
                ))}
              </div>
              {group.notes.map((link) => (
                <p
                  key={link.note}
                  className={`mt-2 text-[11px] leading-relaxed ${
                    link.prefilled ? "text-slate-600" : "text-amber-800"
                  }`}
                >
                  {link.note}
                </p>
              ))}
            </div>
          ))}
          <button
            type="button"
            onClick={copyTrip}
            className="rounded-lg border border-blue-200 bg-white px-3 py-2 text-xs font-bold text-blue-900 transition hover:bg-blue-100"
          >
            Copy trip details
          </button>
        </div>
      )}
      {copyStatus && (
        <p role="status" className="mt-1 text-[11px] text-slate-600">
          {copyStatus}
        </p>
      )}
    </section>
  );
}
