import unittest
from datetime import date
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

import api


class ChatTravelFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(api.app)
        self.session_id = f"test-{uuid4()}"
        api._rate_buckets.clear()

    def tearDown(self) -> None:
        api.sessions.pop(self.session_id, None)
        api.pending_travel_requests.pop(self.session_id, None)
        api.recent_travel_requests.pop(self.session_id, None)

    def send(self, message: str) -> dict:
        response = self.client.post(
            "/chat",
            json={"session_id": self.session_id, "message": message},
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    @patch("core.travel_intent.datetime")
    def test_chat_keeps_trip_details_between_missing_field_questions(
        self, mocked_datetime: Mock
    ) -> None:
        mocked_datetime.now.return_value.date.return_value = date(2026, 12, 10)
        first = self.send("Bhopal se Indore bus")
        self.assertEqual(first["travel_search"]["missing_fields"], ["date"])
        self.assertIn("kis date ko", first["answer"])
        self.assertNotIn("origin city", first["answer"])

        second = self.send("11 December")
        self.assertEqual(second["travel_search"]["status"], "choose_provider")
        self.assertEqual(second["travel_search"]["origin"], "Bhopal")
        self.assertEqual(second["travel_search"]["destination"], "Indore")
        self.assertIn("provider", second["answer"].lower())

        third = self.send("redBus")
        self.assertEqual(third["travel_search"]["status"], "ready")
        self.assertEqual(third["travel_search"]["date"], "2026-12-11")
        self.assertEqual(
            [link["provider"] for link in third["travel_search"]["providers"]],
            ["redbus"],
        )
        self.assertTrue(third["travel_search"]["providers"][0]["prefilled"])
        self.assertEqual(
            third["travel_search"]["providers"][0]["url"],
            "https://www.redbus.in/bus-tickets/bhopal-to-indore?"
            "fromCityName=Bhopal&fromCityId=979&toCityName=Indore&toCityId=313"
            "&doj=11-Dec-2026",
        )
        self.assertEqual(len(api.sessions[self.session_id]), 6)

    def test_train_chat_keeps_route_when_asking_for_date(self) -> None:
        first = self.send("Bhopal se Indore train")
        self.assertEqual(first["travel_search"]["missing_fields"], ["date"])
        self.assertNotIn("origin city", first["answer"])

        second = self.send("11 December")
        self.assertEqual(second["travel_search"]["status"], "ready")
        self.assertEqual(second["travel_search"]["mode"], "trains")
        self.assertEqual(second["travel_search"]["provider"], "irctc")
        self.assertEqual(
            [link["provider"] for link in second["travel_search"]["providers"]],
            ["irctc"],
        )
        self.assertIn("BPL → INDB", second["travel_search"]["copy_text"])

    def test_both_mode_followup_returns_bus_and_train_provider_groups(self) -> None:
        first = self.send("Indore se Mumbai ticket")
        self.assertEqual(first["travel_search"]["status"], "choose_mode")

        second = self.send("dono dikhao")
        self.assertEqual(second["travel_search"]["status"], "choose_mode_both")
        self.assertIn("Kaunsi date?", second["answer"])

        third = self.send("14/12/2026")
        self.assertEqual(third["travel_search"]["status"], "ready")
        self.assertEqual(
            [
                (group["mode"], [link["provider"] for link in group["providers"]])
                for group in third["travel_search"]["providers_group"]
            ],
            [
                ("buses", ["abhibus", "redbus"]),
                ("trains", ["irctc"]),
            ],
        )

    def test_repeated_date_question_shows_accepted_formats(self) -> None:
        first = self.send("Bhopal se Indore train")
        second = self.send("not sure")
        third = self.send("still not sure")

        self.assertNotIn("Agar help chahiye", first["answer"])
        self.assertNotIn("Agar help chahiye", second["answer"])
        self.assertIn("Agar help chahiye", third["answer"])
        for example in ("14/12/2026", "14 Dec 2026", "kal / aaj / parso", "14dec"):
            self.assertIn(example, third["answer"])

    def test_day_only_followup_requests_month(self) -> None:
        self.send("Bhopal se Indore train")
        response = self.send("13")

        self.assertEqual(response["travel_search"]["status"], "need_month")
        self.assertIn("13 kis mahine", response["answer"])

    def test_both_after_completed_mode_keeps_the_selected_mode(self) -> None:
        first = self.send("Bhopal se Indore train 14 Dec 2026")
        self.assertEqual(first["travel_search"]["status"], "ready")

        second = self.send("dono")
        self.assertEqual(second["travel_search"]["status"], "ready")
        self.assertEqual(second["travel_search"]["mode"], "trains")
        self.assertEqual(
            [link["provider"] for link in second["travel_search"]["providers"]],
            ["irctc"],
        )


if __name__ == "__main__":
    unittest.main()
