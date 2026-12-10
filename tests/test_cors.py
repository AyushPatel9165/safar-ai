import unittest

from api import ALLOWED_ORIGINS


class CorsConfigurationTests(unittest.TestCase):
    def test_local_frontend_origins_are_allowed(self) -> None:
        self.assertIn("http://localhost:3000", ALLOWED_ORIGINS)
        self.assertIn("http://127.0.0.1:3000", ALLOWED_ORIGINS)
