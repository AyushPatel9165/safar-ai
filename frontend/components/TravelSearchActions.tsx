"use client";

import { useState } from "react";
import type { ProviderSearchLink, TravelSearchDetails } from "@/lib/types";

interface TravelSearchActionsProps {
  search: Pick<
    TravelSearchDetails,
    "origin" | "destination" | "date" | "mode" | "providers" | "copy_text"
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
  if (link.prefilled) return `${link.label} par search`;
  return `${link.label} kholen (details bharen)`;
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
    search.mode === "buses" ? "Bus" : search.mode === "trains" ? "Train" : "",
  ]
    .filter(Boolean)
    .join(" | ");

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
      {search.providers.length > 0 && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          {search.providers.map((link) => (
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
          <button
            type="button"
            onClick={copyTrip}
            className="rounded-lg border border-blue-200 bg-white px-3 py-2 text-xs font-bold text-blue-900 transition hover:bg-blue-100"
          >
            Copy trip details
          </button>
        </div>
      )}
      {search.providers.map((link) => (
        <p
          key={`${link.provider}-note`}
          className={`mt-2 text-[11px] leading-relaxed ${
            link.prefilled ? "text-slate-600" : "text-amber-800"
          }`}
        >
          {link.note}
        </p>
      ))}
      {copyStatus && (
        <p role="status" className="mt-1 text-[11px] text-slate-600">
          {copyStatus}
        </p>
      )}
    </section>
  );
}
