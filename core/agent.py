import json
import os
import re
import time
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from openai import APIStatusError, OpenAI, OpenAIError

from core.guardrails import check_input, check_output, has_bad_output, mask_pii
from core.logger import log_tool_call
from core.rag import search_guides
from core.tools import (
    CITY_TO_IATA,
    NO_AIRPORT_CITIES,
    search_buses,
    search_flights,
    search_hotels,
    search_trains,
)

load_dotenv()

MODEL = (
    os.getenv("LLM_MODEL", "").strip()
    or os.getenv("GROQ_MODEL", "").strip()
    or "llama-3.3-70b-versatile"
)
TOOL_FUNCTIONS = {
    "search_flights": search_flights,
    "search_trains": search_trains,
    "search_buses": search_buses,
    "search_hotels": search_hotels,
    "search_guides": search_guides,
}

TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_flights",
            "description": "Search and filter flights in Duffel test data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "Origin 3-letter IATA airport code."},
                    "destination": {"type": "string", "description": "Destination 3-letter IATA airport code."},
                    "date": {"type": "string", "description": "Departure date in YYYY-MM-DD."},
                    "return_date": {"type": ["string", "null"], "description": "Optional return date in YYYY-MM-DD."},
                    "adults": {"type": "integer", "description": "Number of adult passengers."},
                    "cabin_class": {"type": "string", "description": "Cabin: economy, premium_economy, business, or first."},
                    "max_price": {"type": ["number", "null"], "description": "Maximum ticket price."},
                    "departure_after": {"type": ["string", "null"], "description": "Earliest departure in HH:MM."},
                    "departure_before": {"type": ["string", "null"], "description": "Latest departure in HH:MM."},
                    "max_stops": {"type": ["integer", "null"], "description": "Maximum allowed stops."},
                    "sort_by": {"type": "string", "description": "Sort by: price, duration, or departure."},
                    "preferred_time": {"type": ["string", "null"], "description": "Preferred departure time in HH:MM (morning=08:00, afternoon=13:00, evening=18:00, night=21:00)."},
                    "time_window_hours": {"type": ["number", "null"], "description": "Window in hours around preferred_time (default 2)."},
                },
                "required": ["origin", "destination", "date"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_trains",
            "description": "Search and filter trains in local sample data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "Origin city name."},
                    "destination": {"type": "string", "description": "Destination city name."},
                    "date": {"type": "string", "description": "Travel date in YYYY-MM-DD."},
                    "max_price": {"type": ["number", "null"], "description": "Maximum ticket price in INR."},
                    "departure_after": {"type": ["string", "null"], "description": "Earliest departure in HH:MM."},
                    "travel_class": {"type": ["string", "null"], "description": "Train class: SL, 3A, 2A, or 1A."},
                    "preferred_time": {"type": ["string", "null"], "description": "Preferred departure time in HH:MM."},
                    "time_window_hours": {"type": ["number", "null"], "description": "Window in hours around preferred_time (default 2)."},
                },
                "required": ["origin", "destination", "date"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_buses",
            "description": "Search and filter buses in local sample data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "Origin city name."},
                    "destination": {"type": "string", "description": "Destination city name."},
                    "date": {"type": "string", "description": "Travel date in YYYY-MM-DD."},
                    "max_price": {"type": ["number", "null"], "description": "Maximum ticket price in INR."},
                    "departure_after": {"type": ["string", "null"], "description": "Earliest departure in HH:MM."},
                    "bus_type": {"type": ["string", "null"], "description": "Bus type: AC sleeper, non-AC seater, or AC seater."},
                    "preferred_time": {"type": ["string", "null"], "description": "Preferred departure time in HH:MM."},
                    "time_window_hours": {"type": ["number", "null"], "description": "Window in hours around preferred_time (default 2)."},
                },
                "required": ["origin", "destination", "date"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_hotels",
            "description": "Search and filter hotels in local sample data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "City name."},
                    "check_in": {"type": "string", "description": "Check-in date in YYYY-MM-DD."},
                    "check_out": {"type": "string", "description": "Check-out date in YYYY-MM-DD."},
                    "guests": {"type": "integer", "description": "Number of guests."},
                    "area": {"type": ["string", "null"], "description": "Preferred area, e.g. Connaught Place."},
                    "min_stars": {"type": ["integer", "null"], "description": "Minimum star rating (1-5)."},
                    "max_price": {"type": ["number", "null"], "description": "Max price per night in INR."},
                    "amenities": {"type": ["array", "null"], "items": {"type": "string"}, "description": "Amenities like wifi, breakfast, pool, parking, AC."},
                    "sort_by": {"type": "string", "description": "Sort by: price, rating, or stars."},
                },
                "required": ["city", "check_in", "check_out"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_guides",
            "description": "Search city guides for sightseeing, food, best season, and local transport.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "User question about the city."},
                    "city": {"type": ["string", "null"], "description": "Optional city filter, e.g. Jaipur."},
                    "k": {"type": "integer", "description": "Number of guide chunks to return."},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
]


def _build_system_prompt() -> str:
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    kal = today + timedelta(days=1)
    parson = today + timedelta(days=2)
    narson = today + timedelta(days=3)
    weekdays = ", ".join(
        f"{(today + timedelta(days=offset)).strftime('%A')}={(today + timedelta(days=offset)).isoformat()}"
        for offset in range(1, 8)
    )
    airports = ", ".join(f"{city.title()}={code}" for city, code in sorted(CITY_TO_IATA.items()))
    no_air = ", ".join(city.title() for city in sorted(NO_AIRPORT_CITIES))
    return f"""You are Safar AI, a polite travel assistant. Match the user's language (English or Roman-script Hinglish; default English). Never use Devanagari, emojis, markdown headings (#), excessive bold (**), or URLs.
Dates: Today={today.isoformat()}, Tomorrow={kal.isoformat()}, DayAfter={parson.isoformat()}, Plus3={narson.isoformat()}, {weekdays}.
Supported cities (airports): {airports}.
No-airport cities (trains/buses/hotels only): {no_air}.
- Greeting (hi, hello, namaste): reply in 1-2 short lines with no bullets, e.g. "Hello! I am Safar AI. Where and when would you like to travel?"
- Convert relative words (today/tomorrow/day after tomorrow/aaj/kal/parson/narson/weekdays) to YYYY-MM-DD. Ask again if a date is in the past.
- Time words: morning=08:00, afternoon=13:00, evening=18:00, night/raat=21:00 (set preferred_time). For "earliest"/"jaldi", set sort_by="departure".
- Once origin, destination, and date are known—even if the user says "book"—immediately call the search tool(s); never refuse to search.
- If mode is unspecified, call search_flights (only if both cities have airports), search_trains, and search_buses. Only mention modes whose tool was actually called.
- Never invent options or claim data not returned by tools. If empty, say: "No data for this route/date in the current data."
- For hotels, only city and dates are required (default 1 guest). For city info/food/season, use search_guides; if no guide is found, say: "I don't have a guide for this city yet."
- After tools run, write only 1 short intro sentence (no URLs, no long lists); the system appends the verified options summary and the booking button note.
- Never complete a booking directly and never ask for name, phone, email, DOB, ID, or card details."""


def _duration_mins(value: str | None) -> int:
    if not value:
        return 10**6
    iso = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?", value)
    if iso:
        return int(iso.group(1) or 0) * 60 + int(iso.group(2) or 0)
    hm = re.search(r"(\d+)h\s*(\d+)?m?", value, re.IGNORECASE)
    if hm:
        return int(hm.group(1) or 0) * 60 + int(hm.group(2) or 0)
    return 10**6


def _item_price(item: dict[str, Any]) -> float:
    for key in ("price", "price_inr", "total_price_inr", "price_per_night_inr"):
        val = item.get(key)
        if isinstance(val, (int, float)):
            return float(val)
    return float("inf")


def _format_option_line(label: str, mode: str, item: dict[str, Any]) -> str:
    if mode == "hotels":
        name = item.get("name", "Hotel")
        area = item.get("area", "")
        per_night = item.get("price_per_night_inr", 0)
        total = item.get("total_price_inr", per_night)
        return f"- {label}: {name} ({area}), INR {per_night:g}/night (total INR {total:g})"
    name = item.get("airline") or item.get("train_name") or item.get("operator") or "Option"
    departs = str(item.get("departs") or "")
    dep_time = departs[11:16] if "T" in departs else departs[:5]
    dur = item.get("duration") or ""
    price = _item_price(item)
    currency = item.get("currency") or "INR"
    return f"- {label}: {name}, departs {dep_time}, {dur}, {currency} {price:g}"


def _build_summary_from_results(mode_results: list[tuple[str, list[dict[str, Any]]]]) -> str:
    lines: list[str] = []
    multi_mode = len(mode_results) > 1
    for mode, items in mode_results:
        if not items:
            continue
        valid = [x for x in items if _item_price(x) < float("inf")]
        if not valid:
            continue
        cheapest = min(valid, key=_item_price)
        prefix = f"[{mode.title()}] " if multi_mode else ""
        if mode == "hotels":
            top_rated = max(valid, key=lambda x: float(x.get("rating") or 0))
            best_val = min(
                valid,
                key=lambda x: (_item_price(x) / max(1.0, _item_price(cheapest)))
                - (float(x.get("rating") or 0) / 5.0),
            )
            lines.append(_format_option_line(f"{prefix}Cheapest", mode, cheapest))
            if top_rated is not cheapest:
                lines.append(_format_option_line(f"{prefix}Top rated", mode, top_rated))
            if best_val is not cheapest and best_val is not top_rated:
                lines.append(_format_option_line(f"{prefix}Best value", mode, best_val))
        else:
            fastest = min(valid, key=lambda x: _duration_mins(str(x.get("duration") or "")))
            lines.append(_format_option_line(f"{prefix}Cheapest", mode, cheapest))
            if fastest is not cheapest:
                lines.append(_format_option_line(f"{prefix}Fastest", mode, fastest))
            if not multi_mode:
                min_p = max(1.0, _item_price(cheapest))
                min_d = max(1, _duration_mins(str(fastest.get("duration") or "")))
                best_val = min(
                    valid,
                    key=lambda x: (_item_price(x) / min_p)
                    + (_duration_mins(str(x.get("duration") or "")) / min_d),
                )
                lines.append(_format_option_line("Best value", mode, best_val))
    if not lines:
        return ""
    lines.append("Use the 'Book (demo)' button on a result card to book.")
    return "\n".join(lines)


def _select_chat_cards(mode_results: list[tuple[str, list[dict[str, Any]]]]) -> list[dict[str, Any]]:
    if not mode_results:
        return []
    if len(mode_results) == 1:
        mode, items = mode_results[0]
        return [{"mode": mode, **item} for item in items[:5] if isinstance(item, dict)]
    selected: list[dict[str, Any]] = []
    per_mode = 2 if len(mode_results) <= 2 else 2
    for mode, items in mode_results:
        for item in items[:per_mode]:
            if isinstance(item, dict) and len(selected) < 5:
                selected.append({"mode": mode, **item})
    return selected[:5]


def _has_explicit_mode(text: str) -> bool:
    return bool(
        re.search(
            r"\b(flight|flights|fly|plane|train|trains|rail|bus|buses|hotel|hotels|room|rooms|stay|guide|eat|food|khana|visit|ghoom)\b",
            text,
            re.IGNORECASE,
        )
    )


def _resolve_city_name(value: str) -> str:
    cleaned = value.strip()
    for city_name, iata in CITY_TO_IATA.items():
        if cleaned.upper() == iata:
            return city_name.title()
    return cleaned


def _trim_history(messages: list[dict[str, Any]], max_messages: int = 12) -> list[dict[str, Any]]:
    if len(messages) <= max_messages:
        return messages
    start = len(messages) - max_messages
    while start < len(messages) and messages[start].get("role") == "tool":
        start += 1
    return messages[start:]


def _compact_tool_result(tool_name: str, result: dict[str, Any]) -> dict[str, Any]:
    results = result.get("results")
    if not isinstance(results, list):
        return result
    if tool_name == "search_guides":
        trimmed = [{"city": r.get("city"), "content": r.get("content")} for r in results[:5]]
        return {"results": trimmed}
    if tool_name == "search_hotels":
        hotel_items = [
            {
                "name": item.get("name"),
                "area": item.get("area"),
                "stars": item.get("stars"),
                "rating": item.get("rating"),
                "price_per_night_inr": item.get("price_per_night_inr"),
                "total_price_inr": item.get("total_price_inr"),
                "nights": item.get("nights"),
                "free_cancellation": item.get("free_cancellation"),
            }
            for item in results[:5]
        ]
        return {"results": hotel_items}
    compact_items: list[dict[str, Any]] = []
    for item in results[:5]:
        entry: dict[str, Any] = {}
        for key in ("airline", "operator", "train_name", "departs", "arrives", "duration", "stops"):
            if item.get(key) is not None:
                entry[key] = item[key]
        if item.get("price") is not None:
            entry["price"] = item["price"]
            entry["currency"] = item.get("currency", "USD")
        elif item.get("price_inr") is not None:
            entry["price"] = item["price_inr"]
            entry["currency"] = "INR"
        compact_items.append(entry)
    out: dict[str, Any] = {"results": compact_items}
    if result.get("note"):
        out["note"] = result["note"]
    return out


def _compact_history(conversation: list[dict[str, Any]]) -> list[dict[str, Any]]:
    last_tool_idx = -1
    for idx, msg in enumerate(conversation):
        if msg.get("role") == "tool":
            last_tool_idx = idx
    if last_tool_idx <= 0:
        return conversation
    compacted: list[dict[str, Any]] = []
    for idx, msg in enumerate(conversation):
        if msg.get("role") == "tool" and idx < last_tool_idx:
            try:
                count = len(json.loads(msg.get("content") or "{}").get("results") or [])
                summary = f"[Previous tool result: {count} options]"
            except (json.JSONDecodeError, TypeError, AttributeError):
                summary = "[Previous tool result summarized]"
            compacted.append({**msg, "content": summary})
        else:
            compacted.append(msg)
    return compacted


def _run_tool(name: str, arguments_json: str) -> dict[str, Any]:
    start = time.perf_counter()
    function = TOOL_FUNCTIONS.get(name)
    if function is None:
        result: dict[str, Any] = {"error": f"Unknown tool: {name}"}
        log_tool_call(name, arguments_json, 0, (time.perf_counter() - start) * 1000, result["error"])
        return result
    try:
        arguments = json.loads(arguments_json)
    except (json.JSONDecodeError, TypeError):
        result = {"error": "Tool arguments are not valid JSON."}
        log_tool_call(name, arguments_json, 0, (time.perf_counter() - start) * 1000, result["error"])
        return result
    if not isinstance(arguments, dict):
        result = {"error": "Tool arguments must be a JSON object."}
        log_tool_call(name, arguments_json, 0, (time.perf_counter() - start) * 1000, result["error"])
        return result
    try:
        raw_result = function(**arguments)
        result = raw_result if isinstance(raw_result, dict) else {"error": "Invalid result from tool."}
    except TypeError as exc:
        result = {"error": f"Invalid tool arguments: {exc}"}
    except Exception as exc:
        result = {"error": f"Tool error: {exc}"}

    latency_ms = (time.perf_counter() - start) * 1000
    results_list = result.get("results")
    result_count = len(results_list) if isinstance(results_list, list) else 0
    log_tool_call(name, arguments, result_count, latency_ms, result.get("error"))
    return result


def _create_completion(
    client: OpenAI,
    model: str,
    messages: list[dict[str, Any]],
) -> Any:
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "tools": TOOLS,
        "tool_choice": "auto",
    }
    if "gpt-oss" in model.lower():
        kwargs["extra_body"] = {
            "reasoning_effort": "low",
            "include_reasoning": False,
        }
    return client.chat.completions.create(**kwargs)


def run_agent_with_results(
    messages: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]], list[str], list[dict[str, Any]], bool]:
    tools_used: list[str] = []
    full_cards: list[dict[str, Any]] = []
    mode_results: list[tuple[str, list[dict[str, Any]]]] = []

    sanitized_messages: list[dict[str, Any]] = []
    last_user_text = ""
    for msg in messages:
        if msg.get("role") == "user" and isinstance(msg.get("content"), str):
            last_user_text = msg["content"]
            sanitized_messages.append({**msg, "content": mask_pii(msg["content"])})
        else:
            sanitized_messages.append(msg)

    is_valid, warning = check_input(last_user_text)
    if not is_valid:
        return warning, sanitized_messages, tools_used, full_cards, False

    api_key = os.getenv("LLM_API_KEY", "").strip() or os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        return (
            "API key not found. Set LLM_API_KEY or GROQ_API_KEY in .env.",
            sanitized_messages,
            tools_used,
            full_cards,
            False,
        )

    base_url = os.getenv("LLM_BASE_URL", "").strip() or "https://api.groq.com/openai/v1"
    model = (
        os.getenv("LLM_MODEL", "").strip()
        or os.getenv("GROQ_MODEL", "").strip()
        or MODEL
    )
    client = OpenAI(api_key=api_key, base_url=base_url)
    sys_msg = {"role": "system", "content": _build_system_prompt()}
    conversation: list[dict[str, Any]] = [
        sys_msg,
        *_trim_history(sanitized_messages, 12),
    ]

    retried_400 = False
    retried_bad_output = False

    for _ in range(5):
        try:
            response = _create_completion(client, model, _compact_history(conversation))
        except APIStatusError as exc:
            err_body = getattr(exc, "body", None) or {}
            err_obj = err_body.get("error", {}) if isinstance(err_body, dict) else {}
            err_code = err_obj.get("code") if isinstance(err_obj, dict) else None
            err_msg = err_obj.get("message") if isinstance(err_obj, dict) else str(exc)
            log_tool_call(
                "llm_error",
                {"status": exc.status_code, "code": err_code},
                0,
                0.0,
                str(err_msg)[:300],
            )
            if exc.status_code == 429:
                return (
                    "Too many requests right now. Please try again in a moment.",
                    sanitized_messages,
                    tools_used,
                    full_cards,
                    False,
                )
            if exc.status_code == 400 and not retried_400:
                retried_400 = True
                if err_code == "tool_use_failed":
                    continue
                conversation = [sys_msg, *_trim_history(conversation[1:], 6)]
                continue
            return (
                "Could not process this request right now. Starting a fresh conversation.",
                [],
                tools_used,
                [],
                True,
            )
        except OpenAIError:
            return (
                "Could not connect to Safar AI. Please check your API key and connection.",
                sanitized_messages,
                tools_used,
                full_cards,
                False,
            )

        message = response.choices[0].message
        if not message.tool_calls:
            raw_answer = message.content or ""
            if has_bad_output(raw_answer):
                if not retried_bad_output:
                    retried_bad_output = True
                    continue
                fallback = _build_summary_from_results(mode_results)
                answer = fallback or "Hello! I am Safar AI. Where and when would you like to travel?"
                return check_output(answer), conversation[1:], tools_used, full_cards, False

            answer = check_output(raw_answer)
            code_summary = _build_summary_from_results(mode_results)
            if code_summary:
                intro = answer.split("\n")[0].strip()
                answer = f"{intro}\n\n{code_summary}" if intro else code_summary
            conversation.append({"role": "assistant", "content": answer})
            return answer, conversation[1:], tools_used, full_cards, False

        conversation.append(
            {
                "role": "assistant",
                "content": message.content,
                "tool_calls": [call.model_dump(exclude_none=True) for call in message.tool_calls],
            }
        )
        called_args: dict[str, dict[str, Any]] = {}
        for tool_call in message.tool_calls:
            fn_name = tool_call.function.name
            tools_used.append(fn_name)
            try:
                parsed_args = json.loads(tool_call.function.arguments or "{}")
                if isinstance(parsed_args, dict):
                    called_args[fn_name] = parsed_args
            except (json.JSONDecodeError, TypeError):
                pass
            result = _run_tool(fn_name, tool_call.function.arguments)
            if fn_name in {"search_flights", "search_trains", "search_buses", "search_hotels"}:
                mode = fn_name.replace("search_", "")
                items = result.get("results") or []
                if isinstance(items, list) and items:
                    mode_results.append((mode, items))
            compact = _compact_tool_result(fn_name, result)
            conversation.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(compact, ensure_ascii=False),
                }
            )

        if not _has_explicit_mode(last_user_text):
            travel_tools = {"search_flights", "search_trains", "search_buses"}
            first_match = next((t for t in travel_tools if t in called_args), None)
            if first_match:
                base_args = called_args[first_match]
                orig = _resolve_city_name(str(base_args.get("origin") or ""))
                dest = _resolve_city_name(str(base_args.get("destination") or ""))
                dt = str(base_args.get("date") or "")
                pref = base_args.get("preferred_time")
                if orig and dest and dt:
                    for extra_tool in ("search_flights", "search_trains", "search_buses"):
                        if extra_tool in tools_used:
                            continue
                        if extra_tool == "search_flights" and (
                            orig.casefold() in NO_AIRPORT_CITIES
                            or dest.casefold() in NO_AIRPORT_CITIES
                        ):
                            continue
                        extra_args = {"origin": orig, "destination": dest, "date": dt}
                        if pref:
                            extra_args["preferred_time"] = pref
                        tools_used.append(extra_tool)
                        extra_res = _run_tool(extra_tool, json.dumps(extra_args))
                        extra_items = extra_res.get("results") or []
                        if isinstance(extra_items, list) and extra_items:
                            mode_results.append((extra_tool.replace("search_", ""), extra_items))
        full_cards = _select_chat_cards(mode_results)

    fallback = _build_summary_from_results(mode_results)
    if fallback:
        return fallback, conversation[1:], tools_used, full_cards, False
    return (
        "Search completed, but no final response was generated. Please try again.",
        sanitized_messages,
        tools_used,
        full_cards,
        False,
    )


def run_agent(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]], list[str]]:
    answer, conv, tools_used, _, _ = run_agent_with_results(messages)
    return answer, conv, tools_used
