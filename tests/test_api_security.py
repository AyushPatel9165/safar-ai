import unittest
from collections import OrderedDict
from datetime import datetime
from os import environ
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

import api
from core.agent import _build_system_prompt
from core.tools import book_flight


class ApiSecurityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(api.app)
        api._rate_buckets.clear()
        self.session_ids: list[str] = []

    def tearDown(self) -> None:
        for session_id in self.session_ids:
            api._discard_session(session_id)
        api._rate_buckets.clear()

    def _chat(self, session_id: str, message: str, forwarded_for: str | None = None):
        headers = (
            {"X-Forwarded-For": forwarded_for} if forwarded_for is not None else None
        )
        return self.client.post(
            "/chat",
            json={"session_id": session_id, "message": message},
            headers=headers,
        )

    def test_malformed_or_injected_session_ids_are_rejected(self) -> None:
        for session_id in (
            "abc",
            "../../etc/passwd",
            "'; DROP TABLE sessions;--",
            "123e4567-e89b-12d3-a456-426614174000",
            "x" * 37,
        ):
            with self.subTest(session_id=session_id):
                response = self._chat(session_id, "hello")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["error"], "Invalid session_id.")
                self.assertNotIn(session_id, api.sessions)

    def test_empty_and_whitespace_messages_get_a_friendly_response(self) -> None:
        for message in ("", "   "):
            with self.subTest(message=message):
                session_id = str(uuid4())
                response = self._chat(session_id, message)
                self.assertEqual(response.status_code, 200)
                self.assertIn("Please enter a message", response.json()["answer"])
                self.assertNotIn(session_id, api.sessions)

    def test_oversized_chat_message_is_rejected(self) -> None:
        response = self._chat(str(uuid4()), "x" * (10 * 1024 * 1024))
        self.assertEqual(response.status_code, 400)
        self.assertIn("message too long", response.json()["error"])

    def test_hindi_and_emoji_messages_are_handled_without_errors(self) -> None:
        session_id = str(uuid4())
        self.session_ids.append(session_id)
        with patch(
            "api.run_agent_with_results",
            return_value=("I could not understand that request.", None, [], [], False),
        ):
            hindi = self._chat(session_id, "भोपाल से इंदौर कल")
            emoji = self._chat(session_id, "🗺️🗺️🗺️")

        self.assertEqual(hindi.status_code, 200)
        self.assertEqual(emoji.status_code, 200)
        self.assertEqual(emoji.json()["answer"], "I could not understand that request.")

    def test_markup_in_chat_is_returned_as_plain_json_text(self) -> None:
        session_id = str(uuid4())
        self.session_ids.append(session_id)
        payloads = (
            "<script>alert('xss')</script>",
            "<img src=x onerror=alert(1)>",
        )
        with patch(
            "api.run_agent_with_results",
            side_effect=[
                (payload, None, [], [], False) for payload in payloads
            ],
        ):
            for payload in payloads:
                response = self._chat(session_id, "please echo this text")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["answer"], payload)

    def test_fifteenth_request_rate_limit_ignores_spoofed_xff(self) -> None:
        with patch.object(api, "TRUST_XFF", False):
            responses = []
            for index in range(1, 16):
                session_id = str(uuid4())
                self.session_ids.append(session_id)
                responses.append(
                    self._chat(
                        session_id,
                        "Bhopal se Indore bus 14 Dec 2026",
                        f"1.2.3.{index}",
                    )
                )

        self.assertEqual([response.status_code for response in responses[:10]], [200] * 10)
        self.assertEqual([response.status_code for response in responses[10:]], [429] * 5)

    def test_1000_unique_sessions_stay_within_configured_cap(self) -> None:
        baseline = len(api.sessions)
        with patch.object(api, "_is_rate_limited", return_value=False):
            for _ in range(1000):
                session_id = str(uuid4())
                self.session_ids.append(session_id)
                response = self._chat(
                    session_id, "Bhopal se Indore bus 14 Dec 2026"
                )
                self.assertEqual(response.status_code, 200)

        self.assertEqual(len(api.sessions) - baseline, 1000)
        self.assertLessEqual(len(api.sessions), api.MAX_SESSIONS)

    def test_session_ttl_evicts_all_session_state(self) -> None:
        session_id = str(uuid4())
        with (
            patch.object(api, "sessions", {session_id: []}),
            patch.object(api, "pending_travel_requests", {session_id: {}}),
            patch.object(api, "recent_travel_requests", {session_id: {}}),
            patch.object(api, "_session_activity", OrderedDict()),
        ):
            api._touch_session(session_id, now=100)
            api._expire_sessions(now=100 + api.SESSION_TTL_SECONDS)
            self.assertNotIn(session_id, api.sessions)
            self.assertNotIn(session_id, api.pending_travel_requests)
            self.assertNotIn(session_id, api.recent_travel_requests)

    def test_chat_history_is_capped_per_session(self) -> None:
        session_id = str(uuid4())
        self.session_ids.append(session_id)
        with (
            patch.object(api, "MAX_SESSION_HISTORY_MESSAGES", 4),
            patch(
                "api.run_agent_with_results",
                return_value=("A short reply.", None, [], [], False),
            ),
        ):
            for message in ("first", "second", "third"):
                response = self._chat(session_id, message)
                self.assertEqual(response.status_code, 200)

        self.assertEqual(len(api.sessions[session_id]), 4)

    def test_session_cap_evicts_least_recently_used_state(self) -> None:
        first, second, third = (str(uuid4()) for _ in range(3))
        with (
            patch.object(api, "sessions", {}),
            patch.object(api, "pending_travel_requests", {}),
            patch.object(api, "recent_travel_requests", {}),
            patch.object(api, "_session_activity", OrderedDict()),
            patch.object(api, "MAX_SESSIONS", 2),
        ):
            for session_id, timestamp in ((first, 1), (second, 2)):
                api._touch_session(session_id, now=timestamp)
                api.sessions[session_id] = []
                api.pending_travel_requests[session_id] = {}
            api._touch_session(first, now=3)
            api._touch_session(third, now=4)

            self.assertNotIn(second, api.sessions)
            self.assertNotIn(second, api.pending_travel_requests)
            self.assertIn(first, api.sessions)
            self.assertIn(third, api._session_activity)

    @patch("core.agent.datetime")
    def test_agent_prompt_uses_ist_calendar_date(
        self, mocked_datetime
    ) -> None:
        mocked_datetime.now.side_effect = (
            datetime(2026, 12, 10, 23, 30, tzinfo=ZoneInfo("Asia/Kolkata")),
            datetime(2026, 12, 11, 0, 30, tzinfo=ZoneInfo("Asia/Kolkata")),
        )
        before_midnight = _build_system_prompt()
        after_midnight = _build_system_prompt()

        self.assertIn("Today=2026-12-10, Tomorrow=2026-12-11", before_midnight)
        self.assertIn("Today=2026-12-11, Tomorrow=2026-12-12", after_midnight)

    @patch.dict(environ, {"DUFFEL_API_KEY": "duffel_live_test-placeholder"})
    @patch("core.tools.requests.get")
    @patch("core.tools.requests.post")
    def test_live_duffel_key_cannot_place_demo_flight_order(
        self, post_request, get_request
    ) -> None:
        response = self.client.post(
            "/book/flight",
            json={
                "offer_id": "offer-placeholder",
                "given_name": "Test",
                "family_name": "Passenger",
                "email": "test@example.com",
                "phone_number": "+10000000000",
                "born_on": "1990-01-01",
                "confirmed": True,
                "pay_demo": True,
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Only Duffel test API keys", response.json()["error"])
        get_request.assert_not_called()
        post_request.assert_not_called()

    @patch.dict(environ, {"DUFFEL_API_KEY": "duffel_test_placeholder"})
    @patch("core.tools._save_booking")
    @patch("core.tools.requests.get")
    @patch("core.tools.requests.post")
    def test_duffel_test_key_can_place_a_mocked_demo_order(
        self, post_request, get_request, save_booking
    ) -> None:
        get_request.return_value.status_code = 200
        get_request.return_value.json.return_value = {
            "data": {
                "total_amount": "10",
                "total_currency": "INR",
                "passengers": [{"id": "pas_placeholder"}],
            }
        }
        post_request.return_value.status_code = 200
        post_request.return_value.json.return_value = {
            "data": {"id": "ord_placeholder", "booking_reference": "TEST-123"}
        }

        result = book_flight(
            offer_id="offer_placeholder",
            passenger={
                "given_name": "Test",
                "family_name": "Passenger",
                "email": "test@example.com",
                "phone_number": "+10000000000",
                "born_on": "1990-01-01",
            },
            confirmed=True,
        )

        self.assertNotIn("error", result)
        get_request.assert_called_once()
        post_request.assert_called_once()
        save_booking.assert_called_once()
