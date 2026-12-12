import json
import os
import re
import time
from collections import OrderedDict, defaultdict, deque
from threading import RLock
from typing import Any

from fastapi import FastAPI, Header, Query, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from core.agent import run_agent_with_results
from core.logger import log_tool_call
from core.tools import (
    book_flight,
    book_hotel,
    list_bookings,
    search_buses,
    search_flights,
    search_hotels,
    search_trains,
)
from core.travel_intent import build_travel_search_response, update_travel_request

CITIES = [
    {"name": "Bhopal", "code": "BHO"},
    {"name": "Indore", "code": "IDR"},
    {"name": "Delhi", "code": "DEL"},
    {"name": "Mumbai", "code": "BOM"},
    {"name": "Bangalore", "code": "BLR"},
    {"name": "Hyderabad", "code": "HYD"},
    {"name": "Pune", "code": "PNQ"},
    {"name": "Jaipur", "code": "JAI"},
    {"name": "Lucknow", "code": "LKO"},
    {"name": "Nagpur", "code": "NAG"},
    {"name": "Itarsi", "code": None},
    {"name": "Ujjain", "code": None},
    {"name": "Jabalpur", "code": "JLR"},
    {"name": "Gwalior", "code": "GWL"},
    {"name": "Kota", "code": None},
    {"name": "Ahmedabad", "code": "AMD"},
    {"name": "Surat", "code": "STV"},
    {"name": "Kolkata", "code": "CCU"},
    {"name": "Chennai", "code": "MAA"},
    {"name": "Chandigarh", "code": "IXC"},
]

_raw_origins = os.getenv(
    "ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
)
ALLOWED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in _raw_origins.split(",")
    if origin.strip() and origin.strip() != "*"
]

app = FastAPI(title="Safar AI")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_CHAT_MESSAGE_LENGTH = 1000
MAX_SESSION_HISTORY_MESSAGES = 40
MAX_SESSIONS = 10_000
SESSION_TTL_SECONDS = 3600
SESSION_ID_PATTERN = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}",
    re.IGNORECASE,
)
# Set only when a trusted reverse proxy overwrites the forwarded IP header.
TRUST_XFF = os.getenv("TRUST_XFF", "false").strip().casefold() in {
    "1",
    "true",
    "yes",
}

sessions: dict[str, list[dict[str, Any]]] = {}
pending_travel_requests: dict[str, dict[str, Any]] = {}
recent_travel_requests: dict[str, dict[str, Any]] = {}
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)
_session_activity: OrderedDict[str, float] = OrderedDict()
_session_lock = RLock()


def _get_client_ip(request: Request) -> str:
    if TRUST_XFF:
        xff = request.headers.get("x-forwarded-for", "")
        if xff.strip():
            return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _discard_session(session_id: str) -> None:
    sessions.pop(session_id, None)
    pending_travel_requests.pop(session_id, None)
    recent_travel_requests.pop(session_id, None)
    _session_activity.pop(session_id, None)


def _expire_sessions(now: float | None = None) -> None:
    current_time = time.monotonic() if now is None else now
    with _session_lock:
        while _session_activity:
            session_id, last_activity = next(iter(_session_activity.items()))
            if current_time - last_activity < SESSION_TTL_SECONDS:
                break
            _discard_session(session_id)


def _touch_session(session_id: str, now: float | None = None) -> None:
    current_time = time.monotonic() if now is None else now
    with _session_lock:
        _expire_sessions(current_time)
        if session_id not in _session_activity:
            if len(_session_activity) >= MAX_SESSIONS:
                oldest_session_id = next(iter(_session_activity))
                _discard_session(oldest_session_id)
        _session_activity[session_id] = current_time
        _session_activity.move_to_end(session_id)


def _trim_session_history(history: list[dict[str, Any]]) -> None:
    if len(history) > MAX_SESSION_HISTORY_MESSAGES:
        del history[:-MAX_SESSION_HISTORY_MESSAGES]


def _is_rate_limited(bucket_key: str, max_calls: int, window_seconds: int) -> bool:
    now = time.time()
    q = _rate_buckets[bucket_key]
    while q and now - q[0] >= window_seconds:
        q.popleft()
    if len(q) >= max_calls:
        return True
    q.append(now)
    return False


@app.exception_handler(Exception)
def _unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"error": "Internal server error."})


@app.exception_handler(RequestValidationError)
async def _request_validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    if request.url.path == "/chat":
        message_too_long = any(
            error.get("loc") == ("body", "message")
            and error.get("type") == "string_too_long"
            for error in exc.errors()
        )
        session_id_too_long = any(
            error.get("loc") == ("body", "session_id")
            and error.get("type") == "string_too_long"
            for error in exc.errors()
        )
        if message_too_long:
            return JSONResponse(
                status_code=400,
                content={
                    "error": (
                        f"message too long (maximum "
                        f"{MAX_CHAT_MESSAGE_LENGTH} characters)."
                    )
                },
            )
        if session_id_too_long:
            return JSONResponse(status_code=400, content={"error": "Invalid session_id."})
        return JSONResponse(status_code=400, content={"error": "Invalid chat request."})
    return await request_validation_exception_handler(request, exc)


class ChatRequest(BaseModel):
    session_id: str = Field(max_length=36)
    message: str = Field(max_length=MAX_CHAT_MESSAGE_LENGTH)


class ChatResponse(BaseModel):
    answer: str
    tools_used: list[str]
    results: list[dict[str, Any]]
    travel_search: dict[str, Any] | None = None


class FlightBookRequest(BaseModel):
    offer_id: str
    given_name: str
    family_name: str
    email: str
    phone_number: str
    born_on: str
    title: str = "mr"
    gender: str = "m"
    confirmed: bool = False
    pay_demo: bool = False


class HotelBookRequest(BaseModel):
    hotel_id: str
    check_in: str
    check_out: str
    guests: int = 1
    confirmed: bool = False
    pay_demo: bool = False


def _tool_response(result: dict[str, Any]) -> JSONResponse:
    if "error" in result:
        error_msg = str(result["error"])
        empty_phrases = (
            "no flights found",
            "no trains found",
            "no buses found",
            "no hotels found",
            "no airport in this city",
        )
        if any(phrase in error_msg.casefold() for phrase in empty_phrases):
            return JSONResponse(
                status_code=200,
                content={
                    "results": [],
                    "message": error_msg,
                    **(
                        {"search_links": result["search_links"]}
                        if result.get("search_links")
                        else {}
                    ),
                },
            )
        return JSONResponse(
            status_code=400,
            content={
                "error": error_msg,
                "results": [],
                **(
                    {"search_links": result["search_links"]}
                    if result.get("search_links")
                    else {}
                ),
            },
        )
    return JSONResponse(
        status_code=200,
        content={
            "results": result.get("results", []),
            **({"search_links": result["search_links"]} if result.get("search_links") else {}),
        },
    )


def _extract_chat_results(messages: list[dict[str, Any]], start_index: int) -> list[dict[str, Any]]:
    call_to_tool: dict[str, str] = {}
    extracted: list[dict[str, Any]] = []
    for msg in messages[start_index:]:
        for call in msg.get("tool_calls") or []:
            call_id = call.get("id")
            fn_name = (call.get("function") or {}).get("name")
            if call_id and fn_name:
                call_to_tool[call_id] = fn_name
        if msg.get("role") == "tool":
            tool_name = call_to_tool.get(msg.get("tool_call_id", ""), "")
            if tool_name not in {"search_flights", "search_trains", "search_buses", "search_hotels"}:
                continue
            try:
                payload = json.loads(msg.get("content") or "{}")
            except json.JSONDecodeError:
                continue
            mode = tool_name.replace("search_", "")
            for item in (payload.get("results") or [])[:3]:
                if isinstance(item, dict):
                    extracted.append({"mode": mode, **item})
    return extracted


@app.get("/")
def root() -> dict[str, str]:
    return {
        "name": "Safar AI API",
        "status": "ok",
        "docs": "/docs",
        "frontend": "http://localhost:3000",
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/cities")
def get_cities() -> dict[str, list[dict[str, str | None]]]:
    return {"cities": CITIES}


@app.get("/search/flights")
def api_search_flights(
    origin: str = Query(..., min_length=2),
    destination: str = Query(..., min_length=2),
    date: str = Query(...),
    return_date: str | None = Query(default=None),
    adults: int = Query(default=1, ge=1, le=9),
    cabin_class: str = Query(default="economy"),
    max_price: float | None = Query(default=None, ge=0),
    departure_after: str | None = Query(default=None),
    departure_before: str | None = Query(default=None),
    max_stops: int | None = Query(default=None, ge=0),
    sort_by: str = Query(default="price"),
) -> JSONResponse:
    result = search_flights(
        origin=origin,
        destination=destination,
        date=date,
        return_date=return_date,
        adults=adults,
        cabin_class=cabin_class,
        max_price=max_price,
        departure_after=departure_after,
        departure_before=departure_before,
        max_stops=max_stops,
        sort_by=sort_by,
    )
    return _tool_response(result)


@app.get("/search/trains")
def api_search_trains(
    origin: str = Query(..., min_length=2),
    destination: str = Query(..., min_length=2),
    date: str = Query(...),
    max_price: float | None = Query(default=None, ge=0),
    departure_after: str | None = Query(default=None),
    travel_class: str | None = Query(default=None),
) -> JSONResponse:
    result = search_trains(
        origin=origin,
        destination=destination,
        date=date,
        max_price=max_price,
        departure_after=departure_after,
        travel_class=travel_class,
    )
    return _tool_response(result)


@app.get("/search/buses")
def api_search_buses(
    origin: str = Query(..., min_length=2),
    destination: str = Query(..., min_length=2),
    date: str = Query(...),
    max_price: float | None = Query(default=None, ge=0),
    departure_after: str | None = Query(default=None),
    bus_type: str | None = Query(default=None),
) -> JSONResponse:
    result = search_buses(
        origin=origin,
        destination=destination,
        date=date,
        max_price=max_price,
        departure_after=departure_after,
        bus_type=bus_type,
    )
    return _tool_response(result)


@app.get("/search/hotels")
def api_search_hotels(
    city: str = Query(..., min_length=2),
    check_in: str = Query(...),
    check_out: str = Query(...),
    guests: int = Query(default=1, ge=1, le=10),
    area: str | None = Query(default=None),
    min_stars: int | None = Query(default=None, ge=1, le=5),
    max_price: float | None = Query(default=None, ge=0),
    amenities: str | None = Query(default=None),
    sort_by: str = Query(default="price"),
) -> JSONResponse:
    result = search_hotels(
        city=city,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
        area=area,
        min_stars=min_stars,
        max_price=max_price,
        amenities=amenities,
        sort_by=sort_by,
    )
    return _tool_response(result)


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, http_request: Request) -> JSONResponse | ChatResponse:
    if not SESSION_ID_PATTERN.fullmatch(request.session_id):
        return JSONResponse(status_code=400, content={"error": "Invalid session_id."})
    if not request.message.strip():
        return ChatResponse(
            answer="Please enter a message.",
            tools_used=[],
            results=[],
        )

    ip = _get_client_ip(http_request)
    if _is_rate_limited(f"chat:min:{ip}", 10, 60) or _is_rate_limited(
        f"chat:day:{ip}", 100, 86400
    ):
        return JSONResponse(
            status_code=429,
            content={"error": "Too many requests. Please try again later."},
        )
    _touch_session(request.session_id)
    history = sessions.setdefault(request.session_id, [])
    previous_travel_request = pending_travel_requests.get(request.session_id)
    if previous_travel_request is None and re.fullmatch(
        r"(?:dono|both|sab)(?:\s+(?:dikhao|bhejo))?|show\s+both",
        request.message.strip(),
        re.IGNORECASE,
    ):
        previous_travel_request = recent_travel_requests.get(request.session_id)
    travel_request = update_travel_request(
        previous_travel_request, request.message
    )
    if travel_request is not None:
        response = build_travel_search_response(travel_request)
        if response["travel_search"]["status"] in {
            "needs_details",
            "need_month",
            "choose_mode",
            "choose_mode_both",
        }:
            repeated_prompt_count = 0
            for previous_message in reversed(history):
                if previous_message.get("role") != "assistant":
                    continue
                previous_prompt = str(previous_message.get("content", "")).split(
                    "\nAgar help chahiye", maxsplit=1
                )[0]
                if previous_prompt != response["answer"]:
                    break
                repeated_prompt_count += 1
            if repeated_prompt_count >= 2:
                response["answer"] += (
                    "\nAgar help chahiye, in formats mein se koi bhi bhejo:\n"
                    "• 14/12/2026\n"
                    "• 14 Dec 2026\n"
                    "• kal / aaj / parso\n"
                    "• 14dec"
                )
        history.extend(
            (
                {"role": "user", "content": request.message},
                {"role": "assistant", "content": response["answer"]},
            )
        )
        _trim_session_history(history)
        if response["travel_search"]["status"] == "ready":
            pending_travel_requests.pop(request.session_id, None)
            recent_travel_requests[request.session_id] = travel_request
        else:
            pending_travel_requests[request.session_id] = travel_request
        return ChatResponse(
            answer=response["answer"],
            tools_used=[],
            results=[],
            travel_search=response["travel_search"],
        )

    pending_messages = [*history, {"role": "user", "content": request.message}]
    answer, _, tools_used, results, reset_session = run_agent_with_results(pending_messages)
    if reset_session:
        sessions[request.session_id] = []
        pending_travel_requests.pop(request.session_id, None)
        recent_travel_requests.pop(request.session_id, None)
        return ChatResponse(answer=answer, tools_used=tools_used, results=[])
    history.append({"role": "user", "content": request.message})
    history.append({"role": "assistant", "content": answer})
    _trim_session_history(history)
    return ChatResponse(answer=answer, tools_used=tools_used, results=results)


@app.post("/book/flight")
def api_book_flight(
    request: FlightBookRequest,
    http_request: Request,
    x_client_id: str | None = Header(default=None, alias="X-Client-Id"),
) -> JSONResponse:
    ip = _get_client_ip(http_request)
    if _is_rate_limited(f"book:{ip}", 20, 3600):
        return JSONResponse(
            status_code=429,
            content={"error": "Too many requests. Please try again later."},
        )
    if not request.confirmed or not request.pay_demo:
        return JSONResponse(
            status_code=400,
            content={"error": "Confirmation and demo payment are both required."},
        )
    start = time.perf_counter()
    result = book_flight(
        offer_id=request.offer_id,
        passenger={
            "given_name": request.given_name,
            "family_name": request.family_name,
            "email": request.email,
            "phone_number": request.phone_number,
            "born_on": request.born_on,
            "title": request.title,
            "gender": request.gender,
        },
        confirmed=request.confirmed,
        client_id=x_client_id,
    )
    latency_ms = (time.perf_counter() - start) * 1000
    log_tool_call(
        "book_flight",
        {"offer_id": request.offer_id, "confirmed": request.confirmed},
        0 if "error" in result else 1,
        latency_ms,
        result.get("error"),
    )
    if "error" in result:
        return JSONResponse(status_code=400, content=result)
    return JSONResponse(status_code=200, content=result)


@app.post("/book/hotel")
def api_book_hotel(
    request: HotelBookRequest,
    http_request: Request,
    x_client_id: str | None = Header(default=None, alias="X-Client-Id"),
) -> JSONResponse:
    ip = _get_client_ip(http_request)
    if _is_rate_limited(f"book:{ip}", 20, 3600):
        return JSONResponse(
            status_code=429,
            content={"error": "Too many requests. Please try again later."},
        )
    if not request.confirmed or not request.pay_demo:
        return JSONResponse(
            status_code=400,
            content={"error": "Confirmation and demo payment are both required."},
        )
    start = time.perf_counter()
    result = book_hotel(
        hotel_id=request.hotel_id,
        check_in=request.check_in,
        check_out=request.check_out,
        guests=request.guests,
        confirmed=request.confirmed,
        client_id=x_client_id,
    )
    latency_ms = (time.perf_counter() - start) * 1000
    log_tool_call(
        "book_hotel",
        {
            "hotel_id": request.hotel_id,
            "check_in": request.check_in,
            "check_out": request.check_out,
            "guests": request.guests,
        },
        0 if "error" in result else 1,
        latency_ms,
        result.get("error"),
    )
    if "error" in result:
        return JSONResponse(status_code=400, content=result)
    return JSONResponse(status_code=200, content=result)


@app.get("/bookings")
def api_list_bookings(
    x_client_id: str | None = Header(default=None, alias="X-Client-Id"),
) -> dict[str, list[dict[str, Any]]]:
    return {"bookings": list_bookings(x_client_id)}
