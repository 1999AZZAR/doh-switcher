import unittest
from unittest.mock import patch

from flask import Flask
from app import routes


class CaptiveRouteTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.secret_key = "test"
        app.testing = True
        routes.register_routes(app)
        self.client = app.test_client()
        self.addCleanup(patch.stopall)
        patch("os.geteuid", return_value=0).start()
        patch.object(routes, "load_providers", return_value=[]).start()
        patch.object(routes, "get_current_provider", return_value=("Test", "9.9.9.9", "9.9.9.9")).start()
        patch.object(routes, "get_service_status", return_value="bypassed").start()
        patch.object(routes, "get_network_info", return_value={}).start()
        patch.object(routes, "is_vpn_mode_active", return_value=False).start()
        self.render = patch.object(routes, "render_template", return_value="manager").start()
        app.config["TEST_INTERVAL"] = 5
        self.client.get("/")
        self.token = self.render.call_args.kwargs["portal_token"]
        self.command = patch.object(routes.subprocess, "run").start()

    def post(self, action="login", token=None, remote="127.0.0.1"):
        return self.client.post("/captive_portal", data={
            "action": action, "csrf_token": self.token if token is None else token
        }, environ_overrides={"REMOTE_ADDR": remote})

    def test_login_prepares_dns_and_redirects_to_http_probe(self):
        response = self.post()
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.location, "http://network-test.debian.org/nm")
        self.assertEqual(self.command.call_args.args[0], ["/usr/local/sbin/doh-captive-portal", "--login"])

    def test_restore_returns_to_manager(self):
        response = self.post("restore")
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.location, "/")
        self.assertEqual(self.command.call_args.args[0][-1], "--restore")

    def test_invalid_or_missing_token_does_not_change_dns(self):
        for token in ("", "invalid", "\u2603"):
            self.assertEqual(self.post(token=token).status_code, 403)
        self.command.assert_not_called()

    def test_remote_requests_do_not_change_dns(self):
        self.assertEqual(self.post(remote="192.168.1.5").status_code, 403)
        self.command.assert_not_called()

    def test_invalid_action_does_not_run_commands(self):
        self.assertEqual(self.post(action="reboot").status_code, 400)
        self.command.assert_not_called()

    def test_helper_failure_shows_server_rendered_error(self):
        self.command.side_effect = OSError("missing helper")
        response = self.post()
        self.assertEqual(response.status_code, 503)
        self.assertIn("Could not prepare Wi-Fi login", self.render.call_args.kwargs["portal_error"])
