import unittest
from datetime import date
from unittest.mock import Mock, patch

from core.deep_links import (
    build_abhibus_url,
    build_irctc_url,
    build_provider_search_links,
    build_redbus_url,
)
from core.tools import search_buses
from core.travel_intent import build_travel_search_response, update_travel_request
from scripts.scrape_buses import normalize_and_merge


class ProviderLinkTests(unittest.TestCase):
    def test_builders_match_browser_verified_urls(self) -> None:
        trip = ("Bhopal", "Indore", "2026-12-11")

        self.assertEqual(
            build_abhibus_url(*trip),
            "https://www.abhibus.com/bus_search/Bhopal/1434/Indore/100/11-12-2026/O",
        )
        self.assertEqual(
            build_redbus_url(*trip),
            "https://www.redbus.in/bus-tickets/bhopal-to-indore?"
            "fromCityName=Bhopal&fromCityId=979&toCityName=Indore&toCityId=313"
            "&doj=11-Dec-2026",
        )

    def test_only_observed_provider_routes_are_prefilled(self) -> None:
        trip = ("Bhopal", "Indore", "2026-12-11")

        self.assertEqual(
            build_abhibus_url(*trip),
            "https://www.abhibus.com/bus_search/Bhopal/1434/Indore/100/11-12-2026/O",
        )
        self.assertEqual(
            build_abhibus_url("bhopal", " INDORE ", "2027-02-01"),
            "https://www.abhibus.com/bus_search/Bhopal/1434/Indore/100/01-02-2027/O",
        )
        self.assertEqual(
            build_redbus_url(*trip),
            "https://www.redbus.in/bus-tickets/bhopal-to-indore?"
            "fromCityName=Bhopal&fromCityId=979&toCityName=Indore&toCityId=313"
            "&doj=11-Dec-2026",
        )
        self.assertEqual(
            build_redbus_url("BHOPAL", "indore", "2026-12-11"),
            build_redbus_url(*trip),
        )
        self.assertEqual(
            build_redbus_url("Bhopal", "Indore", "2027-02-01"),
            "https://www.redbus.in/bus-tickets/bhopal-to-indore?"
            "fromCityName=Bhopal&fromCityId=979&toCityName=Indore&toCityId=313"
            "&doj=01-Feb-2027",
        )
        self.assertEqual(
            build_irctc_url(*trip), "https://www.irctc.co.in/nget/train-search"
        )
        links = build_provider_search_links(*trip, "buses")
        self.assertEqual([link["prefilled"] for link in links], [True, True])
        self.assertEqual(links[0]["url"], build_abhibus_url(*trip))
        self.assertEqual(links[1]["url"], build_redbus_url(*trip))

    def test_unverified_route_stays_on_official_homepages(self) -> None:
        links = build_provider_search_links(
            "Mumbai", "Delhi", "2026-12-11", "buses"
        )
        self.assertEqual(
            [link["url"] for link in links],
            ["https://www.abhibus.com/", "https://www.redbus.in/"],
        )
        self.assertEqual([link["prefilled"] for link in links], [False, False])

    def test_builders_reject_missing_or_invalid_trip_details(self) -> None:
        with self.assertRaises(ValueError):
            build_abhibus_url("", "Indore", "2026-12-11")
        with self.assertRaises(ValueError):
            build_abhibus_url("Bhopal", "Indore", "2027-02-30")
        with self.assertRaises(ValueError):
            build_redbus_url("Bhopal", "Indore", "2027-02-30")
        with self.assertRaises(ValueError):
            build_provider_search_links("Bhopal", "Indore", "2026-12-11", "flights")

    @patch("core.tools._search_local")
    def test_result_page_urls_are_not_exposed_as_bus_booking_links(
        self, search_local: Mock
    ) -> None:
        search_local.return_value = {
            "results": [{"operator": "Sample Bus", "book_url": "https://www.redbus.in/"}]
        }

        result = search_buses("Bhopal", "Indore", "2026-12-11")

        self.assertNotIn("book_url", result["results"][0])
        self.assertEqual(len(result["results"][0]["search_links"]), 2)

    def test_scraper_keeps_listing_url_as_search_url(self) -> None:
        result = normalize_and_merge(
            [
                {
                    "operator": "Sample Bus",
                    "search_url": "https://www.redbus.in/bus-tickets/sample-route",
                    "source_platform": "redBus",
                }
            ],
            "Bhopal",
            "Indore",
            "2026-12-11",
        )

        self.assertEqual(
            result[0]["search_url"],
            "https://www.redbus.in/bus-tickets/sample-route",
        )
        self.assertNotIn("book_url", result[0])


class TravelIntentSessionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.today = date(2026, 12, 10)

    def test_asks_only_for_missing_date_then_retains_trip_details(self) -> None:
        request = update_travel_request(
            None, "Bhopal se Indore bus", today=self.today
        )
        self.assertIsNotNone(request)

        first = build_travel_search_response(request)
        self.assertEqual(first["travel_search"]["missing_fields"], ["date"])
        self.assertIn("kis date ko", first["answer"])
        self.assertNotIn("origin city", first["answer"])

        request = update_travel_request(request, "11 December", today=self.today)
        self.assertEqual(request["origin"], "Bhopal")
        self.assertEqual(request["destination"], "Indore")
        self.assertEqual(request["date"], "2026-12-11")
        self.assertEqual(
            build_travel_search_response(request)["travel_search"]["status"],
            "choose_provider",
        )

    def test_provider_reply_completes_existing_bus_trip(self) -> None:
        request = update_travel_request(
            None,
            "Bhopal se Indore 11 December ko bus",
            today=self.today,
        )
        request = update_travel_request(request, "redBus", today=self.today)

        response = build_travel_search_response(request)
        self.assertEqual(response["travel_search"]["status"], "ready")
        self.assertEqual(response["travel_search"]["origin"], "Bhopal")
        self.assertEqual(response["travel_search"]["destination"], "Indore")
        self.assertEqual(response["travel_search"]["date"], "2026-12-11")
        self.assertEqual(
            [link["provider"] for link in response["travel_search"]["providers"]],
            ["redbus"],
        )
        self.assertTrue(response["travel_search"]["providers"][0]["prefilled"])
        self.assertIn(
            "Route aur date provider page par pre-filled hain.",
            response["answer"],
        )
        self.assertNotIn("Which bus provider", response["answer"])

    def test_irctc_implies_train_provider(self) -> None:
        request = update_travel_request(
            None,
            "Bhopal se Indore 11 December ko IRCTC train",
            today=self.today,
        )

        self.assertEqual(request["mode"], "trains")
        self.assertEqual(request["provider"], "irctc")
        response = build_travel_search_response(request)
        self.assertEqual(response["travel_search"]["status"], "ready")
        self.assertEqual(
            [link["provider"] for link in response["travel_search"]["providers"]],
            ["irctc"],
        )
        self.assertFalse(response["travel_search"]["providers"][0]["prefilled"])
        self.assertIn("pre-filled link verify nahi hua", response["answer"])
        self.assertIn(
            "11-12-2026 | BPL → INDB",
            response["travel_search"]["providers"][0]["copy_text"],
        )


if __name__ == "__main__":
    unittest.main()
