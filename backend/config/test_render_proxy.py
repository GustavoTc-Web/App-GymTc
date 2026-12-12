from django.test import RequestFactory, SimpleTestCase
from rest_framework.throttling import ScopedRateThrottle

from .render_proxy import render_client_address


class RenderClientAddressTests(SimpleTestCase):
    def setUp(self):
        self.ident = render_client_address(ScopedRateThrottle().get_ident)

    def address(self, edge, verified, *, secure=True, proxy="10.0.0.2"):
        request = RequestFactory().get(
            "/api/auth/csrf/", secure=secure, REMOTE_ADDR=proxy,
            headers={
                "CF-Connecting-IP": edge, "True-Client-IP": verified,
                "X-Forwarded-For": "203.0.113.99",
            },
        )
        return self.ident(request)

    def test_visitors_behind_the_same_render_proxy_have_separate_keys(self):
        bar = self.address("192.0.2.5", "192.0.2.5")
        another = self.address("2001:db8::1", "2001:0db8::1")
        self.assertEqual(bar, "192.0.2.5")
        self.assertEqual(another, "2001:db8::1")
        self.assertEqual(self.address("192.0.2.5", "192.0.2.5", proxy="10.0.0.8"), bar)

    def test_missing_inconsistent_or_invalid_headers_keep_the_socket_ip(self):
        for edge, verified in (("", ""), ("", "192.0.2.5"), ("192.0.2.5", "192.0.2.6"), ("192.0.2.5, 192.0.2.6", "192.0.2.5")):
            with self.subTest(edge=edge, verified=verified):
                self.assertEqual(self.address(edge, verified), "10.0.0.2")
        self.assertEqual(self.address("192.0.2.5", "192.0.2.5", secure=False), "10.0.0.2")
