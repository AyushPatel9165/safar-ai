import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import app


MANUAL_ENTRY_NOTE = (
    "Is exact route/date ke liye verified pre-filled link available nahi hai. "
    "Official provider page khulega aur details manually bharni hongi."
)


class SearchProviderLinkMetadataTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.search_results = {
            "results": [{"operator": "Test operator", "price_inr": 100}]
        }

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

    def assert_manual_links(self, links: list[dict], expected_homepages: list[str]) -> None:
        self.assertEqual([link["prefilled"] for link in links], [False] * len(links))
        self.assertEqual([link["url"] for link in links], expected_homepages)
        self.assertEqual([link["note"] for link in links], [MANUAL_ENTRY_NOTE] * len(links))

    def test_verified_bhopal_indore_bus_date_keeps_prefilled_provider_links(self) -> None:
        links = self.get_links(
            "/search/buses", "Bhopal", "Indore", "2026-12-11"
        )

        self.assertEqual(
            [link["provider"] for link in links], ["abhibus", "redbus"]
        )
        self.assertEqual([link["prefilled"] for link in links], [True, True])
        self.assertIn("/bus_search/", links[0]["url"])
        self.assertIn("/bus-tickets/", links[1]["url"])

    def test_other_date_uses_bus_provider_homepages(self) -> None:
        links = self.get_links(
            "/search/buses", "Bhopal", "Indore", "2027-02-01"
        )

        self.assert_manual_links(
            links,
            ["https://www.abhibus.com/", "https://www.redbus.in/"],
        )

    def test_other_route_uses_bus_provider_homepages(self) -> None:
        links = self.get_links(
            "/search/buses", "Bhopal", "Mumbai", "2026-12-11"
        )

        self.assert_manual_links(
            links,
            ["https://www.abhibus.com/", "https://www.redbus.in/"],
        )

    def test_train_search_never_claims_prefilled_irctc_link(self) -> None:
        links = self.get_links(
            "/search/trains", "Bhopal", "Indore", "2026-12-11"
        )

        self.assertEqual([link["provider"] for link in links], ["irctc"])
        self.assert_manual_links(
            links, ["https://www.irctc.co.in/nget/train-search"]
        )


if __name__ == "__main__":
    unittest.main()
