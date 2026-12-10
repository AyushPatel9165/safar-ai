import unittest
from datetime import date
from uuid import uuid4

from fastapi.testclient import TestClient

import api


class ChatTravelFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(api.app)
        self.session_id = f"test-{uuid4()}"

    def tearDown(self) -> None:
        api.sessions.pop(self.session_id, None)
        api.pending_travel_requests.pop(self.session_id, None)

    def send(self, message: str) -> dict:
        response = self.client.post(
            "/chat",
            json={"session_id": self.session_id, "message": message},
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_chat_keeps_trip_details_between_missing_field_questions(self) -> None:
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
        expected_year = date.today().year
        if date(expected_year, 12, 11) < date.today():
            expected_year += 1
        self.assertEqual(
            third["travel_search"]["date"], f"{expected_year}-12-11"
        )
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


if __name__ == "__main__":
    unittest.main()
