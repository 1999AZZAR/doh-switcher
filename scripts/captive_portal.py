#!/usr/bin/env python3
import argparse
import fcntl
import ipaddress
import json
import logging
import os
from pathlib import Path
import re
import subprocess

RESOLV = Path("/etc/resolv.conf")
STATE = Path("/var/lib/doh-switcher/captive-portal.json")
LOCK = Path("/run/lock/doh-switcher-dns.lock")
HOST = "network-test.debian.org"
URL = f"http://{HOST}/nm"


def run(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=12, check=True,
                          env={**os.environ, "LC_ALL": "C"}).stdout.strip()


def valid_servers(values):
    servers = []
    for value in values:
        try:
            address = ipaddress.ip_address(value.strip())
        except ValueError:
            continue
        if not address.is_loopback and not address.is_unspecified and not address.is_multicast:
            servers.append(str(address))
    return list(dict.fromkeys(servers))[:3]


def network():
    for line in run("nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "device").splitlines():
        fields = line.split(":")
        if len(fields) != 3 or fields[1:] != ["wifi", "connected"]:
            continue
        interface = fields[0]
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,15}", interface):
            continue
        uuid = run("nmcli", "-g", "GENERAL.CON-UUID", "device", "show", interface)
        options = run("nmcli", "-g", "DHCP4.OPTION", "device", "show", interface)
        values = []
        for option in options.replace(" | ", "\n").splitlines():
            key, _, value = option.partition(" = ")
            if key == "domain_name_servers":
                values.extend(value.replace(",", " ").split())
        servers = valid_servers(values)
        if servers:
            return {"interface": interface, "uuid": uuid, "servers": servers}
    return None


def probe(net):
    for server in net["servers"]:
        try:
            answers = run("dig", f"@{server}", "+time=2", "+tries=1", "+short", HOST, "A")
            addresses = valid_servers(answers.splitlines())
            if not addresses:
                continue
            response = run(
                "curl", "--silent", "--show-error", "--noproxy", "*",
                "--interface", net["interface"], "--connect-timeout", "3",
                "--max-time", "5", "--max-filesize", "65536",
                "--resolve", f"{HOST}:80:{addresses[0]}", "--write-out", "\n%{http_code}", URL,
            )
            body, _, status = response.rpartition("\n")
            if status == "200" and body.strip() == "NetworkManager is online":
                return "full"
            if status.startswith(("2", "3")) or status in ("401", "403", "511"):
                return "portal"
        except (subprocess.SubprocessError, OSError):
            continue
    return "unknown"


def immutable():
    return "i" in run("lsattr", "-d", str(RESOLV)).split()[0]


def write_resolver(content, locked):
    run("chattr", "-i", str(RESOLV))
    try:
        RESOLV.write_text(content)
    finally:
        if locked:
            run("chattr", "+i", str(RESOLV))


def save(state):
    STATE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = STATE.with_suffix(".tmp")
    with temporary.open("w") as stream:
        os.chmod(temporary, 0o600)
        json.dump(state, stream)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(STATE)


def restore(state):
    if RESOLV.read_text() == state["temporary"]:
        write_resolver(state["original"], state["immutable"])
        logging.info("Restored selected DNS")
    else:
        logging.info("Kept DNS selected manually during Wi-Fi login")
    STATE.unlink(missing_ok=True)


def original_ready(state):
    servers = re.findall(r"^nameserver\s+(\S+)", state["original"], re.MULTILINE)
    for server in servers:
        try:
            ipaddress.ip_address(server)
            answer = run("dig", f"@{server}", "+time=2", "+tries=1", "+short", "example.com", "A")
            if valid_servers(answer.splitlines()):
                return True
        except (ValueError, subprocess.SubprocessError, OSError):
            continue
    return False


def tick(force=False):
    state = json.loads(STATE.read_text()) if STATE.exists() else None
    net = network()
    if state:
        if RESOLV.read_text() != state["temporary"]:
            STATE.unlink()
            return
        if not net or any(net[key] != state[key] for key in ("uuid", "interface", "servers")):
            restore(state)
            state = None
    if not net:
        if force:
            raise RuntimeError("No connected Wi-Fi with network-provided DNS was found")
        return
    result = probe(net)
    logging.info("Wi-Fi %s: %s; login DNS %s", net["interface"], result, bool(state))
    if state:
        if result == "full" and original_ready(state):
            restore(state)
    elif result == "portal" or force:
        temporary = "".join(f"nameserver {server}\n" for server in net["servers"])
        state = {**net, "original": RESOLV.read_text(), "immutable": immutable(), "temporary": temporary}
        save(state)
        try:
            write_resolver(temporary, state["immutable"])
        except Exception:
            write_resolver(state["original"], state["immutable"])
            STATE.unlink(missing_ok=True)
            raise
        logging.info("Enabled network DNS for Wi-Fi login")
        # Let the desktop's captive-portal helper see the redirect.
        try:
            run("nmcli", "networking", "connectivity", "check")
        except (subprocess.SubprocessError, OSError):
            logging.warning("Desktop connectivity check did not complete")


def main():
    parser = argparse.ArgumentParser(description="Temporarily use Wi-Fi DNS for captive-portal login.")
    parser.add_argument("--login", action="store_true", help="Force network DNS until login completes")
    parser.add_argument("--restore", action="store_true", help="Restore the selected DNS immediately")
    parser.add_argument("--status", action="store_true", help="Print state without changing DNS")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.status:
        print(STATE.read_text() if STATE.exists() else "Selected DNS active; no Wi-Fi login in progress")
        return
    if os.geteuid() != 0:
        parser.error("Run with sudo")
    with LOCK.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.restore:
            if STATE.exists():
                restore(json.loads(STATE.read_text()))
        else:
            tick(force=args.login)


if __name__ == "__main__":
    main()
