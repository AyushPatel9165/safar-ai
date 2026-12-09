import json
import os
import time
from datetime import date, timedelta
from typing import Any

from dotenv import load_dotenv
from openai import APIStatusError, OpenAI, OpenAIError

from core.guardrails import check_input, check_output, mask_pii
from core.logger import log_tool_call
from core.rag import search_guides
from core.tools import search_buses, search_flights, search_hotels, search_trains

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
            "description": "Duffel test data mein flights dhoondho aur filter karo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "Origin ka 3-letter IATA airport code."},
                    "destination": {"type": "string", "description": "Destination ka 3-letter IATA airport code."},
                    "date": {"type": "string", "description": "Travel date YYYY-MM-DD me. Aaj, kal, parson jaise shabdon ko system prompt ki dates se convert karo."},
                    "return_date": {"type": ["string", "null"], "description": "Optional return date YYYY-MM-DD mein."},
                    "adults": {"type": "integer", "description": "Adult passengers ki sankhya."},
                    "cabin_class": {"type": "string", "description": "Cabin: economy, premium_economy, business, ya first."},
                    "max_price": {"type": ["number", "null"], "description": "Maximum ticket price."},
                    "departure_after": {"type": ["string", "null"], "description": "Earliest departure HH:MM mein."},
                    "departure_before": {"type": ["string", "null"], "description": "Latest departure HH:MM mein."},
                    "max_stops": {"type": ["integer", "null"], "description": "Maximum allowed stops."},
                    "sort_by": {"type": "string", "description": "Sorting: price, duration, ya departure."},
                    "preferred_time": {"type": ["string", "null"], "description": "Preferred departure time HH:MM me."},
                    "time_window_hours": {"type": ["number", "null"], "description": "Preferred time ke aas-paas window hours me (default 2)."},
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
            "description": "Local sample train data mein trains dhoondho aur filter karo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "Origin city ka naam."},
                    "destination": {"type": "string", "description": "Destination city ka naam."},
                    "date": {"type": "string", "description": "Travel date YYYY-MM-DD me. Aaj, kal, parson jaise shabdon ko system prompt ki dates se convert karo."},
                    "max_price": {"type": ["number", "null"], "description": "Maximum ticket price INR mein."},
                    "departure_after": {"type": ["string", "null"], "description": "Earliest departure HH:MM mein."},
                    "travel_class": {"type": ["string", "null"], "description": "Train class: SL, 3A, 2A, ya 1A."},
                    "preferred_time": {"type": ["string", "null"], "description": "Preferred departure time HH:MM me."},
                    "time_window_hours": {"type": ["number", "null"], "description": "Preferred time ke aas-paas window hours me (default 2)."},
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
            "description": "Local sample bus data mein buses dhoondho aur filter karo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "Origin city ka naam."},
                    "destination": {"type": "string", "description": "Destination city ka naam."},
                    "date": {"type": "string", "description": "Travel date YYYY-MM-DD me. Aaj, kal, parson jaise shabdon ko system prompt ki dates se convert karo."},
                    "max_price": {"type": ["number", "null"], "description": "Maximum ticket price INR mein."},
                    "departure_after": {"type": ["string", "null"], "description": "Earliest departure HH:MM mein."},
                    "bus_type": {"type": ["string", "null"], "description": "Bus type: AC sleeper, non-AC seater, ya AC seater."},
                    "preferred_time": {"type": ["string", "null"], "description": "Preferred departure time HH:MM me."},
                    "time_window_hours": {"type": ["number", "null"], "description": "Preferred time ke aas-paas window hours me (default 2)."},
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
            "description": "Local sample hotel data mein hotels dhoondho aur filter karo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "City ka naam."},
                    "check_in": {"type": "string", "description": "Check-in date YYYY-MM-DD me."},
                    "check_out": {"type": "string", "description": "Check-out date YYYY-MM-DD me."},
                    "guests": {"type": "integer", "description": "Guests ki sankhya."},
                    "area": {"type": ["string", "null"], "description": "Preferred area, jaise Connaught Place."},
                    "min_stars": {"type": ["integer", "null"], "description": "Minimum star rating (1-5)."},
                    "max_price": {"type": ["number", "null"], "description": "Max price per night INR me."},
                    "amenities": {"type": ["array", "null"], "items": {"type": "string"}, "description": "Amenities jaise wifi, breakfast, pool, parking, AC."},
                    "sort_by": {"type": "string", "description": "Sorting: price, rating, ya stars."},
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
            "description": "City guides se ghoomne, khane, season aur local transport ki jaankari dhoondho.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Guide mein dhoondhne ke liye user ka sawal."},
                    "city": {"type": ["string", "null"], "description": "Optional city filter, jaise Jaipur."},
                    "k": {"type": "integer", "description": "Return karne wale relevant guide chunks ki sankhya."},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
]

def _build_system_prompt() -> str:
    today = date.today()
    kal = today + timedelta(days=1)
    parson = today + timedelta(days=2)
    narson = today + timedelta(days=3)
    weekdays = ", ".join(
        f"{(today + timedelta(days=offset)).strftime('%A')}={(today + timedelta(days=offset)).isoformat()}"
        for offset in range(1, 8)
    )
    return f"""Aap Safar AI ke travel assistant hain. Apna naam "Main Safar AI hoon" bolein, user ko hamesha "aap" kahein (kabhi "tum" nahi), aur saaf chhota Hinglish use karein. Sirf Roman script (English letters) me likho, Devanagari kabhi mat likho.
Dates: Aaj={today.isoformat()}, Kal={kal.isoformat()}, Parson={parson.isoformat()}, Narson={narson.isoformat()}, {weekdays}.
- Greeting (hi, hello, namaste) par sirf 1-2 line me bina bullets aur bina emoji jawab dein, jaise: "Namaste! Main Safar AI hoon. Kahan se kahan aur kab jaana hai?"
- Emoji bilkul use mat karein. Markdown heading (#) ya zyada bold (**) mat lagayein.
- Jawab chhota rakhein. Sirf zaroori missing cheez (kahan se, kahan, kab) pucho; ek saath 4-5 sawal mat pucho. Hotel, budget ya preference tabhi pucho jab user ne unka zikr kiya ho.
- Andar ka tareeka (date conversion, tool, API, IATA) user ko mat batayein; seedha kaam karein.
- Aaj/kal/parson/narson/tomorrow/day after tomorrow/is Friday/next Monday ko upar ki dates se YYYY-MM-DD me badlein; past date ho to dobara pucho.
- Jab kahan se, kahan aur kab mil jaye to turant tool chalayein, pehle sawal mat pucho.
- Airport codes: Bhopal=BHO, Indore=IDR, Delhi=DEL, Mumbai=BOM, Bangalore=BLR, Hyderabad=HYD, Pune=PNQ, Jaipur=JAI, Lucknow=LKO, Nagpur=NAG.
- Mode na bataya ho to flight, train, bus teeno search karein. Search ke baad sabse sasta, sabse tez aur best value 3 options chhoti saaf list me ek-ek line me dein (naam, time, duration, price currency ke saath; train/bus ka book_url dein). End me likhein: "Booking ke liye result card ka 'Book (demo)' button dabayein."
- Flight data Duffel test hai aur train/bus/hotel sample hai, ye sirf pehli search me ek chhoti line me batayein, har jawab me nahi.
- Hotel search ke liye sirf city aur dates zaroori hain. Guests na bataye to 1 guest maanke seedha search_hotels chalao, guests mat pucho. Check-out ya raatein na bataye to hi pucho. Flight + hotel ek saath maange to dono tool chalakar total trip cost batayein.
- City info, khana ya season ke liye search_guides use karein aur sirf guide results batayein.
- Kabhi booking khud mat karein, kabhi mat kahein ki booking ho gayi, aur naam, phone, email, DOB, ID ya card chat me mat maangein."""


def _compact_tool_result(tool_name: str, result: dict[str, Any]) -> dict[str, Any]:
    results = result.get("results")
    if not isinstance(results, list):
        return result
    if tool_name == "search_guides":
        trimmed = [{"city": r.get("city"), "content": r.get("content")} for r in results[:5]]
        return {"results": trimmed}
    if tool_name == "search_hotels":
        hotel_items = []
        for item in results[:5]:
            hotel_items.append(
                {
                    "name": item.get("name"),
                    "area": item.get("area"),
                    "stars": item.get("stars"),
                    "rating": item.get("rating"),
                    "price_per_night_inr": item.get("price_per_night_inr"),
                    "total_price_inr": item.get("total_price_inr"),
                    "nights": item.get("nights"),
                    "free_cancellation": item.get("free_cancellation"),
                    "book_url": item.get("book_url"),
                }
            )
        return {"results": hotel_items}
    compact_items: list[dict[str, Any]] = []
    for item in results[:5]:
        entry: dict[str, Any] = {}
        for key in ("airline", "operator", "train_name", "departs", "arrives", "duration", "stops", "book_url"):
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
        result = {"error": "Tool arguments valid JSON nahi hain."}
        log_tool_call(name, arguments_json, 0, (time.perf_counter() - start) * 1000, result["error"])
        return result
    if not isinstance(arguments, dict):
        result = {"error": "Tool arguments JSON object hone chahiye."}
        log_tool_call(name, arguments_json, 0, (time.perf_counter() - start) * 1000, result["error"])
        return result
    try:
        raw_result = function(**arguments)
        result = raw_result if isinstance(raw_result, dict) else {"error": "Tool se invalid result mila."}
    except TypeError as exc:
        result = {"error": f"Tool arguments valid nahi hain: {exc}"}
    except Exception as exc:
        result = {"error": f"Tool error: {exc}"}

    latency_ms = (time.perf_counter() - start) * 1000
    results_list = result.get("results")
    result_count = len(results_list) if isinstance(results_list, list) else 0
    log_tool_call(name, arguments, result_count, latency_ms, result.get("error"))
    return result


def run_agent(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]], list[str]]:
    tools_used: list[str] = []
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
        return warning, sanitized_messages, tools_used

    api_key = os.getenv("LLM_API_KEY", "").strip() or os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        return "API key nahi mili. `.env` mein LLM_API_KEY ya GROQ_API_KEY set karo.", sanitized_messages, tools_used

    base_url = os.getenv("LLM_BASE_URL", "").strip() or "https://api.groq.com/openai/v1"
    model = (
        os.getenv("LLM_MODEL", "").strip()
        or os.getenv("GROQ_MODEL", "").strip()
        or MODEL
    )
    client = OpenAI(api_key=api_key, base_url=base_url)
    conversation: list[dict[str, Any]] = [
        {"role": "system", "content": _build_system_prompt()},
        *sanitized_messages,
    ]
    for _ in range(5):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=_compact_history(conversation),
                tools=TOOLS,
                tool_choice="auto",
            )
        except APIStatusError as exc:
            if exc.status_code == 429:
                return "Abhi requests zyada hain. Thodi der baad try karo.", conversation[1:], tools_used
            return f"Safar AI service error ({exc.status_code}). Thodi der baad try karo.", conversation[1:], tools_used
        except OpenAIError:
            return (
                "Safar AI se abhi connect nahi ho pa raha. API key aur connection check karo.",
                conversation[1:],
                tools_used,
            )

        message = response.choices[0].message
        if not message.tool_calls:
            answer = check_output(
                message.content or "Safar AI ko abhi jawab nahi mila. Dobara try karo."
            )
            conversation.append({"role": "assistant", "content": answer})
            return answer, conversation[1:], tools_used

        conversation.append(
            {
                "role": "assistant",
                "content": message.content,
                "tool_calls": [call.model_dump(exclude_none=True) for call in message.tool_calls],
            }
        )
        for tool_call in message.tool_calls:
            tools_used.append(tool_call.function.name)
            result = _run_tool(
                tool_call.function.name,
                tool_call.function.arguments,
            )
            compact = _compact_tool_result(tool_call.function.name, result)
            conversation.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(compact, ensure_ascii=False),
                }
            )
    return (
        "Search complete ho gayi, lekin final jawab nahi mila. Thodi der baad dobara poochho.",
        conversation[1:],
        tools_used,
    )
