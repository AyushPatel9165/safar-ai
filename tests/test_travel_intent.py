import unittest
from datetime import date, datetime, timedelta
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from core.deep_links import (
    build_abhibus_url,
    build_google_flights_url,
    build_indigo_url,
    build_irctc_url,
    build_provider_search_links,
    build_redbus_url,
)
from core.tools import search_buses, search_trains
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
            build_provider_search_links("Bhopal", "Indore", "2026-12-11", "hotels")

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

    @patch("core.tools._search_local")
    def test_bhopal_indore_future_date_prefilled_true(self, search_local: Mock) -> None:
        future = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=7)
        future_iso = future.isoformat()
        search_local.return_value = {"results": [{"operator": "Sample Bus"}]}

        result = search_buses("Bhopal", "Indore", future_iso)
        links = result["search_links"]

        self.assertEqual([link["prefilled"] for link in links], [True, True])
        self.assertEqual(links[0]["url"], build_abhibus_url("Bhopal", "Indore", future_iso))
        self.assertEqual(links[1]["url"], build_redbus_url("Bhopal", "Indore", future_iso))

    @patch("core.tools._search_local")
    def test_bhopal_indore_past_date_prefilled_false(self, search_local: Mock) -> None:
        past_iso = (datetime.now(ZoneInfo("Asia/Kolkata")).date() - timedelta(days=3)).isoformat()
        search_local.return_value = {"results": [{"operator": "Sample Bus"}]}

        result = search_buses("Bhopal", "Indore", past_iso)
        links = result["search_links"]

        self.assertEqual([link["prefilled"] for link in links], [False, False])
        self.assertEqual([link["url"] for link in links], ["https://www.abhibus.com/", "https://www.redbus.in/"])
        self.assertIn("Pichhli date hai", links[0]["note"])

    @patch("core.tools._search_local")
    def test_mumbai_pune_prefilled_false(self, search_local: Mock) -> None:
        future_iso = (datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=7)).isoformat()
        search_local.return_value = {"results": [{"operator": "Sample Bus"}]}

        result = search_buses("Mumbai", "Pune", future_iso)
        links = result["search_links"]

        self.assertEqual([link["prefilled"] for link in links], [False, False])
        self.assertEqual([link["url"] for link in links], ["https://www.abhibus.com/", "https://www.redbus.in/"])
        self.assertIn("Bhopal → Indore", links[0]["note"])

    @patch("core.tools._search_local")
    def test_irctc_any_date_prefilled_false(self, search_local: Mock) -> None:
        future_iso = (datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=7)).isoformat()
        search_local.return_value = {"results": [{"train_name": "Express"}]}

        result = search_trains("Bhopal", "Indore", future_iso)
        links = result["search_links"]

        self.assertEqual([link["provider"] for link in links], ["irctc"])
        self.assertEqual([link["prefilled"] for link in links], [False])
        self.assertEqual(links[0]["url"], "https://www.irctc.co.in/nget/train-search")


class TravelIntentSessionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.today = date(2026, 12, 10)

    def test_ambiguous_route_asks_bus_or_train_without_provider_links(self) -> None:
        for message in (
            "Mumbai se Indore ke liye ticket batao",
            "Mumbai se Indore jana hai",
            "Indore se Mumbai jana hai",
        ):
            with self.subTest(message=message):
                request = update_travel_request(None, message, today=self.today)
                self.assertIsNotNone(request)

                response = build_travel_search_response(request)
                self.assertEqual(response["travel_search"]["status"], "choose_mode")
                self.assertIsNone(response["travel_search"]["mode"])
                self.assertEqual(response["travel_search"]["providers"], [])
                self.assertIn("bus ya train?", response["answer"].casefold())

    def test_explicit_bus_and_train_modes_show_their_provider_links(self) -> None:
        cases = (
            (
                "Mumbai se Indore train ticket 12 Dec 2026",
                "trains",
                ["irctc"],
            ),
            (
                "Mumbai se Indore bus ticket 12 Dec 2026",
                "buses",
                ["abhibus", "redbus"],
            ),
        )
        for message, expected_mode, expected_providers in cases:
            with self.subTest(message=message):
                request = update_travel_request(None, message, today=self.today)
                self.assertIsNotNone(request)
                response = build_travel_search_response(request)
                self.assertEqual(response["travel_search"]["mode"], expected_mode)
                self.assertEqual(
                    [
                        link["provider"]
                        for link in response["travel_search"]["providers"]
                    ],
                    expected_providers,
                )
                if expected_mode == "trains":
                    self.assertFalse(
                        response["travel_search"]["providers"][0]["prefilled"]
                    )

    def test_concatenated_mode_words_are_recognized(self) -> None:
        cases = (
            ("Bhopal se Mumbai trainse", "trains", "irctc"),
            ("Bhopal se Mumbai busse", "buses", None),
            ("Bhopal se Mumbai train se", "trains", "irctc"),
            ("Bhopal se Mumbai train", "trains", "irctc"),
            ("Bhopal se Mumbai trains", "trains", "irctc"),
            ("Bhopal se Mumbai rail", "trains", "irctc"),
            ("Bhopal se Mumbai bus se", "buses", None),
            ("Bhopal se Mumbai bus", "buses", None),
            ("Bhopal se Mumbai buses", "buses", None),
        )
        for message, expected_mode, expected_provider in cases:
            with self.subTest(message=message):
                request = update_travel_request(None, message, today=self.today)
                self.assertIsNotNone(request)
                response = build_travel_search_response(request)
                self.assertEqual(response["travel_search"]["mode"], expected_mode)
                self.assertEqual(
                    response["travel_search"]["provider"], expected_provider
                )
                self.assertEqual(response["travel_search"]["missing_fields"], ["date"])
                self.assertIn("date", response["answer"])

    def test_mode_only_followups_preserve_session_route_and_date(self) -> None:
        request = update_travel_request(
            None,
            "Mumbai se Indore jana hai cal ke liye ticket batao",
            today=self.today,
        )
        self.assertIsNotNone(request)
        request = update_travel_request(request, "bus se jana hai", today=self.today)
        self.assertEqual(request["origin"], "Mumbai")
        self.assertEqual(request["destination"], "Indore")
        self.assertEqual(request["date"], "2026-12-11")
        self.assertEqual(request["mode"], "buses")
        response = build_travel_search_response(request)
        self.assertIn("Mumbai → Indore", response["travel_search"]["copy_text"])
        self.assertNotIn("Bus → Jana Hai", response["travel_search"]["copy_text"])

        request = update_travel_request(
            None, "Bhopal se Mumbai jana hai", today=self.today
        )
        self.assertIsNotNone(request)
        request = update_travel_request(request, "train se jana hai", today=self.today)
        self.assertEqual(request["origin"], "Bhopal")
        self.assertEqual(request["destination"], "Mumbai")
        self.assertEqual(request["mode"], "trains")

    def test_supported_mode_only_phrases_do_not_parse_as_city_pairs(self) -> None:
        cases = (
            ("bus", "buses"),
            ("bus se", "buses"),
            ("busse jana hai", "buses"),
            ("bus se jana hai", "buses"),
            ("buses", "buses"),
            ("train", "trains"),
            ("train se", "trains"),
            ("trainse", "trains"),
            ("train se jana hai", "trains"),
            ("rail se", "trains"),
        )
        for message, expected_mode in cases:
            with self.subTest(message=message):
                request = update_travel_request(
                    None, "Mumbai se Indore jana hai", today=self.today
                )
                self.assertIsNotNone(request)
                request = update_travel_request(request, message, today=self.today)
                self.assertEqual(request["origin"], "Mumbai")
                self.assertEqual(request["destination"], "Indore")
                self.assertEqual(request["mode"], expected_mode)

    def test_mode_only_followup_without_session_route_asks_for_cities(self) -> None:
        request = update_travel_request(None, "bus se jana hai", today=self.today)
        self.assertIsNotNone(request)
        self.assertIsNone(request["origin"])
        self.assertIsNone(request["destination"])

        response = build_travel_search_response(request)
        self.assertIn("origin city", response["answer"])
        self.assertIn("destination city", response["answer"])

    def test_concatenated_mode_followup_preserves_cities(self) -> None:
        request = update_travel_request(
            None, "Mumbai se Indore jana hai", today=self.today
        )
        self.assertIsNotNone(request)
        request = update_travel_request(request, "trainse", today=self.today)
        self.assertEqual(request["origin"], "Mumbai")
        self.assertEqual(request["destination"], "Indore")
        self.assertEqual(request["mode"], "trains")

        explicit_route = update_travel_request(
            None, "Mumbai se Indore trainse", today=self.today
        )
        self.assertIsNotNone(explicit_route)
        self.assertEqual(explicit_route["origin"], "Mumbai")
        self.assertEqual(explicit_route["destination"], "Indore")
        self.assertEqual(explicit_route["mode"], "trains")

    def test_free_form_routes_accept_unlisted_cities_and_from_to_syntax(self) -> None:
        cases = (
            ("Nashik se Mysuru bus 12 Dec 2026", "Nashik", "Mysuru"),
            ("Bhopal se Mumbai bus 12 Dec 2026", "Bhopal", "Mumbai"),
            ("Indore se Pune train 14/12/2026", "Indore", "Pune"),
            ("from Nashik to Mysuru bus 12 Dec 2026", "Nashik", "Mysuru"),
            ("from Pune to Delhi train 14/12/2026", "Pune", "Delhi"),
        )
        for message, origin, destination in cases:
            with self.subTest(message=message):
                request = update_travel_request(None, message, today=self.today)
                self.assertIsNotNone(request)
                self.assertEqual(request["origin"], origin)
                self.assertEqual(request["destination"], destination)

    def test_new_explicit_route_and_verified_bus_prefill_remain_supported(self) -> None:
        route = update_travel_request(
            None, "Nashik se Mysuru bus 12 Dec 2026", today=self.today
        )
        self.assertIsNotNone(route)
        route_response = build_travel_search_response(route)
        self.assertEqual(route["origin"], "Nashik")
        self.assertEqual(route["destination"], "Mysuru")
        self.assertIn("Nashik → Mysuru", route_response["travel_search"]["copy_text"])

        future_label = (
            datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=7)
        ).strftime("%d %b %Y")
        verified = update_travel_request(
            None,
            f"Bhopal se Indore bus {future_label} redBus",
            today=self.today,
        )
        self.assertIsNotNone(verified)
        verified_links = build_travel_search_response(verified)["travel_search"][
            "providers"
        ]
        self.assertEqual(len(verified_links), 1)
        self.assertEqual(verified_links[0]["provider"], "redbus")
        self.assertTrue(verified_links[0]["prefilled"])

    def test_unsupported_flight_request_does_not_ask_for_a_date(self) -> None:
        request = update_travel_request(
            None,
            "Mumbai se Indore hotel bhi hai kya",
            today=self.today,
        )
        self.assertIsNotNone(request)

        response = build_travel_search_response(request)
        self.assertEqual(response["travel_search"]["status"], "unsupported_mode")
        self.assertEqual(response["travel_search"]["providers"], [])
        self.assertNotIn("date", response["answer"].casefold())

    def test_retained_date_is_disclosed_and_source_is_returned(self) -> None:
        request = update_travel_request(
            None, "Mumbai se Indore bus", today=self.today
        )
        self.assertIsNotNone(request)
        self.assertEqual(
            build_travel_search_response(request)["travel_search"]["status"],
            "needs_details",
        )

        request = update_travel_request(request, "12 Dec 2026", today=self.today)
        self.assertEqual(request["date"], "2026-12-12")
        self.assertEqual(request["date_source"], "user_input")
        self.assertEqual(
            build_travel_search_response(request)["travel_search"]["status"],
            "choose_provider",
        )

        request = update_travel_request(
            request, "Mumbai se Delhi bus", today=self.today
        )
        response = build_travel_search_response(request)
        self.assertEqual(request["date_source"], "session_retained")
        self.assertEqual(
            response["travel_search"]["date_source"], "session_retained"
        )
        self.assertIn("Pichhli session ki date use kar raha hun: 12 Dec 2026", response["answer"])

    def test_provider_notes_explain_manual_and_prefilled_routes(self) -> None:
        unverified_request = update_travel_request(
            None,
            "Mumbai se Indore bus 12 Dec 2026",
            today=self.today,
        )
        self.assertIsNotNone(unverified_request)
        unverified = build_travel_search_response(unverified_request)
        for link in unverified["travel_search"]["providers"]:
            self.assertFalse(link["prefilled"])
            self.assertIn("details manually bharni hongi", link["note"])
            self.assertIn("Bhopal → Indore ke liye future travel dates", link["note"])
            self.assertEqual(
                link["url"],
                "https://www.abhibus.com/"
                if link["provider"] == "abhibus"
                else "https://www.redbus.in/",
            )

        future_label = (
            datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=7)
        ).strftime("%d %b %Y")
        verified_request = update_travel_request(
            None,
            f"Bhopal se Indore bus {future_label}",
            today=self.today,
        )
        self.assertIsNotNone(verified_request)
        verified = build_travel_search_response(verified_request)
        for link in verified["travel_search"]["providers"]:
            self.assertTrue(link["prefilled"])
            self.assertIn("auto-filled hain", link["note"])

    def test_free_form_city_names_use_manual_provider_homepages(self) -> None:
        request = update_travel_request(
            None,
            "Nashik se Mysuru bus 12 Dec 2026",
            today=self.today,
        )
        self.assertIsNotNone(request)
        self.assertEqual(request["origin"], "Nashik")
        self.assertEqual(request["destination"], "Mysuru")
        response = build_travel_search_response(request)
        self.assertEqual(response["travel_search"]["status"], "choose_provider")
        links = response["travel_search"]["providers"]
        self.assertEqual([link["prefilled"] for link in links], [False, False])
        self.assertEqual(
            [link["url"] for link in links],
            ["https://www.abhibus.com/", "https://www.redbus.in/"],
        )
        self.assertTrue(
            all(
                "details manually bharni hongi" in link["note"]
                for link in links
            )
        )

    def test_prefilled_chat_links_are_limited_to_verified_route_and_date(self) -> None:
        future_label = (
            datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=7)
        ).strftime("%d %b %Y")
        past_label = (
            datetime.now(ZoneInfo("Asia/Kolkata")).date() - timedelta(days=3)
        ).strftime("%d %b %Y")
        for provider in ("AbhiBus", "redBus"):
            with self.subTest(provider=provider):
                request = update_travel_request(
                    None,
                    f"Bhopal se Indore bus {future_label} {provider}",
                    today=self.today,
                )
                self.assertIsNotNone(request)
                links = build_travel_search_response(request)["travel_search"][
                    "providers"
                ]
                self.assertEqual(len(links), 1)
                self.assertTrue(links[0]["prefilled"])

        request = update_travel_request(
            None,
            f"Bhopal se Indore bus {past_label} redBus",
            today=self.today,
        )
        self.assertIsNotNone(request)
        link = build_travel_search_response(request)["travel_search"]["providers"][0]
        self.assertFalse(link["prefilled"])
        self.assertEqual(link["url"], "https://www.redbus.in/")

    def test_numeric_date_formats_and_relative_date_aliases(self) -> None:
        cases = (
            ("Indore se Mumbai train 14/12/2026", "2026-12-14"),
            ("Indore se Mumbai train 14-12-2026", "2026-12-14"),
            ("Indore se Mumbai train 14 Dec 2026", "2026-12-14"),
            ("Indore se Mumbai train 14 December 2026", "2026-12-14"),
            ("Indore se Mumbai train 14dec", "2026-12-14"),
            ("Indore se Mumbai train 14062026", "2026-06-14"),
            ("Indore se Mumbai train 140626", "2026-06-14"),
            ("Indore se Mumbai train kal", "2026-12-11"),
            ("Indore se Mumbai train cal", "2026-12-11"),
            ("Indore se Mumbai train kl", "2026-12-11"),
            ("Indore se Mumbai train kall", "2026-12-11"),
            ("Indore se Mumbai train aaj", "2026-12-10"),
            ("Indore se Mumbai train aj", "2026-12-10"),
            ("Indore se Mumbai train parso", "2026-12-12"),
            ("Indore se Mumbai train parson", "2026-12-12"),
            ("Indore se Mumbai train pso", "2026-12-12"),
            ("Indore se Mumbai train today", "2026-12-10"),
            ("Indore se Mumbai train tomorrow", "2026-12-11"),
            ("Indore se Mumbai train tmrw", "2026-12-11"),
            ("Indore se Mumbai train day after tomorrow", "2026-12-12"),
        )
        for message, expected_date in cases:
            with self.subTest(message=message):
                request = update_travel_request(None, message, today=self.today)
                self.assertIsNotNone(request)
                response = build_travel_search_response(request)
                self.assertEqual(response["travel_search"]["date"], expected_date)
                self.assertEqual(response["travel_search"]["status"], "ready")

    @patch("core.travel_intent.datetime")
    def test_relative_dates_use_patched_asia_kolkata_today(
        self, mocked_datetime: Mock
    ) -> None:
        mocked_datetime.now.return_value.date.return_value = self.today
        for token in ("kal", "kl"):
            with self.subTest(token=token):
                request = update_travel_request(
                    None, f"Indore se Mumbai train {token}"
                )
                self.assertIsNotNone(request)
                self.assertEqual(request["date"], "2026-12-11")
        mocked_datetime.now.assert_called_with(ZoneInfo("Asia/Kolkata"))

    def test_requested_numeric_and_compact_date_prompts(self) -> None:
        cases = (
            (
                "Indore se Mumbai train 14dec",
                "2026-12-14",
                ["irctc"],
            ),
            (
                "Indore se Mumbai train 14/12/2026",
                "2026-12-14",
                ["irctc"],
            ),
            (
                "Indore se Mumbai bus 14062026",
                "2026-06-14",
                ["abhibus", "redbus"],
            ),
            (
                "Indore se Mumbai bus 12 12 2026",
                "2026-12-12",
                ["abhibus", "redbus"],
            ),
        )
        for message, expected_date, expected_providers in cases:
            with self.subTest(message=message):
                request = update_travel_request(None, message, today=self.today)
                self.assertIsNotNone(request)
                response = build_travel_search_response(request)
                self.assertEqual(response["travel_search"]["date"], expected_date)
                self.assertEqual(
                    [
                        link["provider"]
                        for link in response["travel_search"]["providers"]
                    ],
                    expected_providers,
                )

    def test_date_only_number_keeps_requesting_the_date(self) -> None:
        for day in ("13", "14"):
            with self.subTest(day=day):
                request = update_travel_request(
                    None, f"Indore se Mumbai train {day}", today=self.today
                )
                self.assertIsNotNone(request)
                response = build_travel_search_response(request)
                self.assertEqual(response["travel_search"]["status"], "need_month")
                self.assertIsNone(response["travel_search"]["date"])
                self.assertIn("kis mahine", response["answer"])

    def test_both_modes_show_all_providers_even_before_date_is_known(self) -> None:
        request = update_travel_request(
            None, "Indore se Mumbai dono dikhao", today=self.today
        )
        self.assertIsNotNone(request)
        response = build_travel_search_response(request)
        self.assertEqual(response["travel_search"]["status"], "choose_mode_both")
        self.assertEqual(response["travel_search"]["date"], None)
        self.assertEqual(
            [
                link["provider"]
                for link in response["travel_search"]["providers"]
            ],
            ["abhibus", "redbus", "irctc"],
        )
        self.assertTrue(
            all(
                not link["prefilled"]
                for link in response["travel_search"]["providers"]
            )
        )

    def test_named_provider_selection_and_mode_mismatch(self) -> None:
        future_label = (
            datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=7)
        ).strftime("%d %b %Y")
        cases = (
            (
                f"Bhopal se Indore bus {future_label} AbhiBus",
                ["abhibus"],
                True,
            ),
            (
                "Indore se Mumbai bus 12 Dec 2026 AbhiBus",
                ["abhibus"],
                False,
            ),
            (
                "Indore se Mumbai bus 12 Dec 2026 redBus",
                ["redbus"],
                False,
            ),
            (
                "Indore se Mumbai train 12 Dec 2026 IRCTC",
                ["irctc"],
                False,
            ),
        )
        for message, expected_providers, expected_prefilled in cases:
            with self.subTest(message=message):
                request = update_travel_request(None, message, today=self.today)
                self.assertIsNotNone(request)
                response = build_travel_search_response(request)
                links = response["travel_search"]["providers"]
                self.assertEqual(
                    [link["provider"] for link in links], expected_providers
                )
                self.assertEqual(links[0]["prefilled"], expected_prefilled)
                self.assertIn(
                    (
                        "auto-filled hain"
                        if expected_prefilled
                        else "details manually bharni hongi"
                    ),
                    links[0]["note"],
                )

        for message, provider in (
            ("Indore se Mumbai train 12 Dec 2026 AbhiBus", "abhibus"),
            ("Indore se Mumbai bus 12 Dec 2026 IRCTC", "irctc"),
        ):
            with self.subTest(message=message):
                request = update_travel_request(None, message, today=self.today)
                self.assertIsNotNone(request)
                response = build_travel_search_response(request)
                self.assertEqual(response["travel_search"]["providers"], [])
                self.assertIn("bus ya train?", response["answer"].casefold())
                self.assertIsNone(request["provider"])

    def test_unsupported_modes_never_ask_for_a_date(self) -> None:
        for mode in ("hotel", "car", "cab"):
            with self.subTest(mode=mode):
                request = update_travel_request(
                    None, f"Indore se Mumbai {mode} hai kya", today=self.today
                )
                self.assertIsNotNone(request)
                response = build_travel_search_response(request)
                self.assertEqual(
                    response["travel_search"]["status"], "unsupported_mode"
                )
                self.assertNotIn("date", response["answer"].casefold())

    def test_cal_remains_a_relative_date_alias(self) -> None:
        request = update_travel_request(
            None, "Indore se Mumbai jana hai cal", today=self.today
        )
        self.assertIsNotNone(request)
        response = build_travel_search_response(request)
        self.assertEqual(response["travel_search"]["status"], "choose_mode")
        self.assertEqual(response["travel_search"]["date"], "2026-12-11")

    @patch("core.travel_intent.datetime")
    def test_kal_uses_the_ist_calendar_day_at_midnight_boundary(
        self, mocked_datetime: Mock
    ) -> None:
        cases = (
            (
                datetime(2026, 12, 10, 23, 30, tzinfo=ZoneInfo("Asia/Kolkata")),
                "2026-12-11",
            ),
            (
                datetime(2026, 12, 11, 0, 30, tzinfo=ZoneInfo("Asia/Kolkata")),
                "2026-12-12",
            ),
        )
        for current_time, expected_date in cases:
            with self.subTest(current_time=current_time):
                mocked_datetime.now.return_value = current_time
                request = update_travel_request(
                    None, "Bhopal se Indore bus kal", today=None
                )
                self.assertIsNotNone(request)
                self.assertEqual(request["date"], expected_date)

    def test_day_only_requests_month_or_uses_existing_date_month(self) -> None:
        request = update_travel_request(
            None, "Indore se Mumbai train 13", today=self.today
        )
        self.assertIsNotNone(request)
        response = build_travel_search_response(request)
        self.assertEqual(response["travel_search"]["status"], "need_month")
        self.assertIn("13 kis mahine", response["answer"])

        request = update_travel_request(
            None, "Indore se Mumbai train 12 Dec 2026", today=self.today
        )
        request = update_travel_request(request, "13", today=self.today)
        self.assertEqual(request["date"], "2026-12-13")
        self.assertEqual(
            build_travel_search_response(request)["travel_search"]["status"],
            "ready",
        )

        request = update_travel_request(
            None, "Indore se Mumbai train December", today=self.today
        )
        request = update_travel_request(request, "13", today=self.today)
        self.assertEqual(request["date"], "2026-12-13")

    def test_both_modes_return_bus_and_train_provider_groups(self) -> None:
        request = update_travel_request(
            None, "Indore se Mumbai ticket", today=self.today
        )
        self.assertIsNotNone(request)
        self.assertEqual(
            build_travel_search_response(request)["travel_search"]["status"],
            "choose_mode",
        )

        request = update_travel_request(
            request, "dono dikhao", today=self.today
        )
        self.assertTrue(request["both_modes"])
        self.assertEqual(
            build_travel_search_response(request)["travel_search"]["status"],
            "choose_mode_both",
        )

        request = update_travel_request(
            request, "14/12/2026", today=self.today
        )
        response = build_travel_search_response(request)
        self.assertEqual(response["travel_search"]["status"], "ready")
        self.assertEqual(
            [
                (group["mode"], [link["provider"] for link in group["providers"]])
                for group in response["travel_search"]["providers_group"]
            ],
            [
                ("buses", ["abhibus", "redbus"]),
                ("trains", ["irctc"]),
            ],
        )

    def test_common_both_mode_phrases_are_recognized(self) -> None:
        for phrase in ("both", "sab dikhao", "both bhejo", "show both"):
            with self.subTest(phrase=phrase):
                request = update_travel_request(
                    None, f"Indore se Mumbai {phrase}", today=self.today
                )
                self.assertIsNotNone(request)
                self.assertTrue(request["both_modes"])
                self.assertEqual(
                    build_travel_search_response(request)["travel_search"]["status"],
                    "choose_mode_both",
                )

    def test_mode_already_selected_is_not_changed_by_both_request(self) -> None:
        request = update_travel_request(
            None, "Indore se Mumbai train 14 Dec 2026", today=self.today
        )
        request = update_travel_request(request, "dono dikhao", today=self.today)
        response = build_travel_search_response(request)
        self.assertEqual(response["travel_search"]["mode"], "trains")
        self.assertFalse(request["both_modes"])
        self.assertEqual(
            [link["provider"] for link in response["travel_search"]["providers"]],
            ["irctc"],
        )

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
        future_date = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=7)
        future_label = future_date.strftime("%d %B")
        request = update_travel_request(
            None,
            f"Bhopal se Indore {future_label} ko bus",
            today=self.today,
        )
        request = update_travel_request(request, "redBus", today=self.today)

        response = build_travel_search_response(request)
        self.assertEqual(response["travel_search"]["status"], "ready")
        self.assertEqual(response["travel_search"]["origin"], "Bhopal")
        self.assertEqual(response["travel_search"]["destination"], "Indore")
        self.assertEqual(response["travel_search"]["date"], future_date.isoformat())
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
        self.assertIn(
            "Is exact route/date ke liye verified pre-filled link available nahi hai.",
            response["answer"],
        )
        self.assertIn(
            "11-12-2026 | BPL → INDB",
            response["travel_search"]["providers"][0]["copy_text"],
        )

    def test_google_flights_url_and_unknown_city_fallback(self) -> None:
        self.assertEqual(
            build_google_flights_url("BHO", "IDR", "2026-12-21"),
            "https://www.google.com/travel/flights/search?tfs=CBwQAhoeEgoyMDI2LTEyLTIxagcIARIDQkhPcgcIARIDSURSQAFIAXABggELCP___________wGYAQI&tfu=EgYIABAAGAA",
        )
        self.assertEqual(
            build_google_flights_url("BOM", "DEL", "2026-12-21"),
            "https://www.google.com/travel/flights/search?tfs=CBwQAhoeEgoyMDI2LTEyLTIxagcIARIDQk9NcgcIARIDREVMQAFIAXABggELCP___________wGYAQI&tfu=EgYIABAAGAA",
        )
        self.assertEqual(
            build_google_flights_url("Bhopal", "Delhi", "2026-12-21"),
            "https://www.google.com/travel/flights/search?tfs=CBwQAhoeEgoyMDI2LTEyLTIxagcIARIDQkhPcgcIARIDREVMQAFIAXABggELCP___________wGYAQI&tfu=EgYIABAAGAA",
        )
        self.assertEqual(
            build_google_flights_url("UnknownCity", "Delhi", "2026-12-21"),
            "https://www.google.com/travel/flights",
        )
        links = build_provider_search_links("UnknownCity", "Delhi", "2026-12-21", "flights")
        self.assertEqual(len(links), 2)
        self.assertEqual([link["provider"] for link in links], ["google_flights", "indigo"])
        self.assertEqual([link["prefilled"] for link in links], [False, False])
        self.assertEqual(build_indigo_url("Bhopal", "Delhi", "2026-12-21"), "https://www.goindigo.in/")

    def test_flight_intent_and_airline_mentions_use_google_flights(self) -> None:
        future_date = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=7)
        future_label = future_date.strftime("%d %b %Y")
        for msg in (
            f"Bhopal se Delhi flight {future_label}",
            f"Bhopal se Delhi Air India flight {future_label}",
        ):
            with self.subTest(msg=msg):
                request = update_travel_request(None, msg, today=self.today)
                self.assertIsNotNone(request)
                self.assertEqual(request["mode"], "flights")
                self.assertEqual(request["origin"], "Bhopal")
                self.assertEqual(request["destination"], "Delhi")
                self.assertEqual(request["date"], future_date.isoformat())
                response = build_travel_search_response(request)
                self.assertEqual(response["travel_search"]["status"], "ready")
                links = response["travel_search"]["providers"]
                self.assertEqual(len(links), 1)
                self.assertEqual(links[0]["provider"], "google_flights")
                self.assertTrue(links[0]["prefilled"])
                self.assertIn("https://www.google.com/travel/flights/search?tfs=", links[0]["url"])
                self.assertIn("Google Flights pe one-way search pre-filled hai", links[0]["note"])

    def test_indigo_selection_and_sab_dikhao_include_all_providers(self) -> None:
        future_date = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=7)
        future_label = future_date.strftime("%d %b %Y")

        indigo_req = update_travel_request(
            None, f"Bhopal se Delhi IndiGo {future_label}", today=self.today
        )
        self.assertIsNotNone(indigo_req)
        self.assertEqual(indigo_req["mode"], "flights")
        self.assertEqual(indigo_req["provider"], "indigo")
        indigo_resp = build_travel_search_response(indigo_req)
        indigo_links = indigo_resp["travel_search"]["providers"]
        self.assertEqual([link["provider"] for link in indigo_links], ["indigo"])
        self.assertFalse(indigo_links[0]["prefilled"])
        self.assertEqual(indigo_links[0]["url"], "https://www.goindigo.in/")

        sab_req = update_travel_request(
            None, f"Bhopal se Indore {future_label}", today=self.today
        )
        sab_req = update_travel_request(sab_req, "sab dikhao", today=self.today)
        self.assertIsNotNone(sab_req)
        sab_resp = build_travel_search_response(sab_req)
        self.assertEqual(
            [link["provider"] for link in sab_resp["travel_search"]["providers"]],
            ["abhibus", "redbus", "irctc", "google_flights", "indigo"],
        )

    def test_short_route_flight_warning_shown_only_when_no_direct_flight(self) -> None:
        future_date = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=7)
        future_label = future_date.strftime("%d %b %Y")

        for msg in (
            f"Bhopal se Indore flight {future_label}",
            f"Indore se Bhopal flight {future_label}",
            f"Mumbai se Pune flight {future_label}",
            f"Delhi se Jaipur flight {future_label}",
            f"Chennai se Bangalore flight {future_label}",
        ):
            with self.subTest(msg=msg):
                req = update_travel_request(None, msg, today=self.today)
                self.assertIsNotNone(req)
                resp = build_travel_search_response(req)
                self.assertIn("direct flight nahi hai", resp["answer"])
                self.assertEqual(resp["travel_search"]["providers"][0]["provider"], "google_flights")

        for msg in (
            f"Mumbai se Delhi flight {future_label}",
            f"Delhi se Bangalore flight {future_label}",
        ):
            with self.subTest(msg=msg):
                req = update_travel_request(None, msg, today=self.today)
                self.assertIsNotNone(req)
                resp = build_travel_search_response(req)
                self.assertNotIn("direct flight nahi hai", resp["answer"])


if __name__ == "__main__":
    unittest.main()
