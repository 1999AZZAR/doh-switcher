import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "captive_portal", Path(__file__).resolve().parents[1] / "scripts" / "captive_portal.py"
)
portal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(portal)


class CaptivePortalTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        self.resolver = root / "resolv.conf"
        self.state = root / "state.json"
        self.original = "nameserver 100.102.210.20\n"
        self.resolver.write_text(self.original)
        self.net = {"interface": "wlan0", "uuid": "wifi-one", "servers": ["192.168.1.1"]}
        for name, value in (("RESOLV", self.resolver), ("STATE", self.state)):
            patcher = patch.object(portal, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.network = patch.object(portal, "network", return_value=self.net).start()
        self.probe = patch.object(portal, "probe", return_value="portal").start()
        patch.object(portal, "immutable", return_value=True).start()
        self.run = patch.object(portal, "run", return_value="").start()
        self.addCleanup(patch.stopall)

    def test_portal_uses_network_dns_then_restores_after_login(self):
        portal.tick()
        self.assertEqual(self.resolver.read_text(), "nameserver 192.168.1.1\n")
        self.assertTrue(self.state.exists())
        self.probe.return_value = "full"
        with patch.object(portal, "original_ready", return_value=True):
            portal.tick()
        self.assertEqual(self.resolver.read_text(), self.original)
        self.assertFalse(self.state.exists())

    def test_unknown_or_full_network_keeps_custom_dns(self):
        for status in ("unknown", "full"):
            self.probe.return_value = status
            portal.tick()
            self.assertEqual(self.resolver.read_text(), self.original)
            self.assertFalse(self.state.exists())

    def test_waits_for_tailnet_dns_after_login(self):
        portal.tick()
        self.probe.return_value = "full"
        with patch.object(portal, "original_ready", return_value=False):
            portal.tick()
        self.assertEqual(self.resolver.read_text(), "nameserver 192.168.1.1\n")
        self.assertTrue(self.state.exists())

    def test_disconnect_restores_custom_dns(self):
        portal.tick()
        self.network.return_value = None
        portal.tick()
        self.assertEqual(self.resolver.read_text(), self.original)
        self.assertFalse(self.state.exists())

    def test_manual_provider_selection_is_preserved(self):
        portal.tick()
        self.resolver.write_text("nameserver 9.9.9.9\n")
        portal.tick()
        self.assertEqual(self.resolver.read_text(), "nameserver 9.9.9.9\n")
        self.assertFalse(self.state.exists())

    def test_network_switch_does_not_keep_old_dhcp_dns(self):
        portal.tick()
        self.network.return_value = {**self.net, "uuid": "wifi-two", "servers": ["10.0.0.1"]}
        self.probe.return_value = "unknown"
        portal.tick()
        self.assertEqual(self.resolver.read_text(), self.original)

    def test_state_is_saved_before_resolver_change(self):
        def write(content, locked):
            self.assertTrue(self.state.exists())
            self.resolver.write_text(content)
        with patch.object(portal, "write_resolver", side_effect=write):
            portal.tick()

    def test_failed_write_rolls_back(self):
        def write(content, locked):
            self.resolver.write_text(content)
            if "192.168." in content:
                raise OSError("write failure")
        with patch.object(portal, "write_resolver", side_effect=write):
            with self.assertRaises(OSError):
                portal.tick()
        self.assertEqual(self.resolver.read_text(), self.original)
        self.assertFalse(self.state.exists())

    def test_probe_binds_wifi_and_bypasses_custom_dns(self):
        with patch.object(portal, "run", side_effect=["140.248.130.132", "NetworkManager is online\n200"]) as run:
            result = probe_function(self.net)
        self.assertEqual(result, "full")
        args = run.call_args.args
        self.assertIn("--interface", args)
        self.assertIn("wlan0", args)
        self.assertIn("--resolve", args)
        self.assertNotIn("--location", args)

    def test_invalid_dns_answers_are_rejected(self):
        self.assertEqual(portal.valid_servers(["evil.example", "127.0.0.1", "0.0.0.0", "192.168.1.1"]), ["192.168.1.1"])

    def test_http_redirect_is_portal_without_following_login_url(self):
        with patch.object(portal, "run", side_effect=["192.168.1.1", "\n302"]):
            self.assertEqual(probe_function(self.net), "portal")

    def test_timeout_is_not_mistaken_for_a_portal(self):
        with patch.object(portal, "run", side_effect=portal.subprocess.TimeoutExpired("dig", 2)):
            self.assertEqual(probe_function(self.net), "unknown")

    def test_force_requires_a_connected_wifi(self):
        self.network.return_value = None
        with self.assertRaises(RuntimeError):
            portal.tick(force=True)
        self.assertEqual(self.resolver.read_text(), self.original)

    def test_nmcli_aggregated_dhcp_options(self):
        with patch.object(portal, "run", side_effect=[
            "wlan0:wifi:connected\ntailscale0:tun:connected (externally)",
            "wifi-one",
            "dhcp_lease_time = 3600 | domain_name_servers = 192.168.1.1 192.168.1.2 | routers = 192.168.1.1",
        ]):
            self.assertEqual(network_function(), {**self.net, "servers": ["192.168.1.1", "192.168.1.2"]})


probe_function = portal.probe
network_function = portal.network

if __name__ == "__main__":
    unittest.main()
