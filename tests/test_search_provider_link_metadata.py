import unittest
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from api import app


MANUAL_ENTRY_NOTE = (
    "Verified pre-filled links Bhopal → Indore ke liye hain. Baaki routes manual entry."
)
PAST_DATE_NOTE = (
    "Pichhli date hai. Official page pe aaj ya future date select karein."
)


class SearchProviderLinkMetadataTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.search_results = {
            "results": [{"operator": "Test operator", "price_inr": 100}]
        }
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        self.future_date = (today + timedelta(days=7)).isoformat()
        self.past_date = (today - timedelta(days=3)).isoformat()

    def get_links(
        self, endpoint: str, origin: str, destination: str, travel_date: str
    ) -> list[dict]:
        with patch("core.tools._search_local", return_value=self.search_results):
            response = self.client.get(
                endpoint,
                params={
                    "origin": origin,
                    "destination": destination,
                    "date": travel_date,
                },
            )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        links = payload["search_links"]
        self.assertEqual(payload["results"][0]["search_links"], links)
        return links

    def assert_manual_links(
        self, links: list[dict], expected_homepages: list[str], expected_note: str = MANUAL_ENTRY_NOTE
    ) -> None:
        self.assertEqual([link["prefilled"] for link in links], [False] * len(links))
        self.assertEqual([link["url"] for link in links], expected_homepages)
        self.assertEqual([link["note"] for link in links], [expected_note] * len(links))

    def test_verified_bhopal_indore_bus_date_keeps_prefilled_provider_links(self) -> None:
        links = self.get_links(
            "/search/buses", "Bhopal", "Indore", self.future_date
        )

        self.assertEqual(
            [link["provider"] for link in links], ["abhibus", "redbus"]
        )
        self.assertEqual([link["prefilled"] for link in links], [True, True])
        self.assertIn("/bus_search/", links[0]["url"])
        self.assertIn("/bus-tickets/", links[1]["url"])

    def test_other_date_uses_bus_provider_homepages(self) -> None:
        links = self.get_links(
            "/search/buses", "Bhopal", "Indore", self.past_date
        )

        self.assert_manual_links(
            links,
            ["https://www.abhibus.com/", "https://www.redbus.in/"],
            expected_note=PAST_DATE_NOTE,
        )

    def test_other_route_uses_bus_provider_homepages(self) -> None:
        links = self.get_links(
            "/search/buses", "Bhopal", "Mumbai", self.future_date
        )

        self.assert_manual_links(
            links,
            ["https://www.abhibus.com/", "https://www.redbus.in/"],
        )

    def test_train_search_never_claims_prefilled_irctc_link(self) -> None:
        links = self.get_links(
            "/search/trains", "Bhopal", "Indore", self.future_date
        )

        self.assertEqual([link["provider"] for link in links], ["irctc"])
        self.assert_manual_links(
            links, ["https://www.irctc.co.in/nget/train-search"]
        )


if __name__ == "__main__":
    unittest.main()
