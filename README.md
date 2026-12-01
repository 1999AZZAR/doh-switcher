# DoH Switcher

A modern, web-based interface to manage and switch between DNS over HTTPS (DoH) providers for your system. DoH Switcher allows you to easily select, test, and manage your DNS over HTTPS providers through an intuitive interface.

### Standard Cloudflared Mode
![DoH Switcher Normal Mode](assets/demo/Screenshot_normal.png)

### Privacy VPN Mode Active
![VPN Active Banner](assets/demo/Screenshot_vpn_active.png)

### Dedicated VPN Settings
![VPN Settings](assets/demo/Screenshot_vpn_settings.png)

## Table of Contents

- [Overview](#overview)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
  - [Uninstallation](#uninstallation)
- [Features](#features)
  - [Service Controls](#service-controls)
  - [DoH Provider Management](#doh-provider-management)
  - [Performance Testing](#performance-testing)
- [Default Providers](#default-providers)
- [Adding Custom Providers](#adding-custom-providers)
- [Technical Details](#technical-details)
  - [How it works](#how-it-works)
  - [File Structure](#file-structure)
  - [Logging](#logging)
- [Troubleshooting](#troubleshooting)
  - [Service Not Running](#service-not-running)
  - [Failed Tests](#failed-tests)
  - [Permission Issues](#permission-issues)
- [Security Considerations](#security-considerations)
- [License](#license)
- [Contributing](#contributing)
- [Acknowledgments](#acknowledgments)

## Overview

DoH Switcher is a Flask-based web application that helps you manage the DNS over HTTPS service running on your system. It works with Cloudflared as the DoH proxy service and allows you to:

- Switch between different DoH providers with a single click
- Test and compare latency between providers
- Add custom DoH providers
- Backup and restore your configuration
- Monitor service status

## Prerequisites

The `install.sh` script will automatically check for Cloudflared and install it if missing. You can run:

```bash
sudo ./install.sh
```

to install all required components.

If you prefer to install prerequisites manually, see the [Prerequisites guide](Prerequisites/README.md) in the Prerequisites folder.

## Installation

1. Clone this repository and enter the directory:
   
   ```bash
   git clone https://github.com/1999AZZAR/doh-switcher.git
   cd doh-switcher
   ```

2. Run the installer scripts:
   
   First, install the base application and Cloudflared:
   ```bash
   sudo ./install.sh
   ```
   
   *(Optional)* Then, install the Privacy VPN Mode stack (Unbound, DNSCrypt, WARP):
   ```bash
   sudo ./scripts/install_vpn_stack.sh
   ```
   
   This will:
   
   - Install the `cdns` alias
   - Create a Python virtual environment and install dependencies
   - Set up and start the systemd service
   - Add the `cdns` alias to your shell configuration

3. Reload your shell configuration:
   
   ```bash
   source ~/.bashrc  # or ~/.zshrc, ~/.profile
   ```

4. Launch the Web UI:
   
   ```bash
   cdns
   ```
   
   This will silently start the service and open your browser.

### Uninstallation

To remove DoH Switcher and clean up all components, run:

```bash
sudo ./uninstall.sh
```

This will:

- Stop any running Web UI processes and the systemd service
- Remove the service unit, application files, logs, and alias

## Features

### Service Controls

- **Privacy VPN Mode**: Seamlessly switch from Cloudflared to a hardened privacy stack (Unbound + DNSCrypt-proxy + WARP) with a single click.
- **Backup Config**: Save your current DoH providers configuration
- **Restore Config**: Restore a previously saved configuration
- **Test All Providers**: Measure latency and connectivity of all providers at once**: Save your current DoH providers configuration
- **Restore Config**: Restore a previously saved configuration
- **Test All Providers**: Measure latency and connectivity of all providers at once

### DoH Provider Management

- **View Current Provider**: See which DoH provider is currently active
- **Service Status Monitoring**: Check if the Cloudflared service is running
- **Switch Providers**: Change your DoH provider with a single click
- **Test Individual Providers**: Check the performance of specific providers
- **Add Custom Providers**: Add your own DoH provider endpoints
- **Delete Custom Providers**: Remove custom providers you no longer need

### Performance Testing

The application performs one type of test:

- **Ping Test**: Basic connectivity test to the provider's host

## Default Providers

The application comes with these pre-configured providers:

- Cloudflare (`https://cloudflare-dns.com/dns-query`)
- Google (`https://dns.google/dns-query`)
- Quad9 (`https://dns.quad9.net/dns-query`)
- NextDNS (`https://dns.nextdns.io`)
- AdGuard (`https://dns.adguard.com/dns-query`)

## Adding Custom Providers

To add a custom DoH provider:

1. Enter the provider name in the "Provider Name" field
2. Enter the DoH URL in the "DoH URL" field
3. Click "Add Provider"

The application will validate the DoH URL before adding it to ensure it's a valid DNS over HTTPS endpoint.

## Technical Details

### How it works

![DoH Switcher Dual-Mode Architecture](assets/doh-switcher-illustrations/01-dual-mode-architecture.jpg)

DoH Switcher operates in two distinct modes:

**1. Standard DoH Mode (Cloudflared)**
Manages the Cloudflared service by:
1. Modifying the systemd service file located at `/etc/systemd/system/cloudflared.service`
2. Updating the `--upstream` parameter to point to your selected DoH provider
3. Reloading the systemd daemon and restarting the service

**2. Privacy VPN Mode**
A specialized privacy stack that replaces Cloudflared on-demand:
- **Unbound**: Acts as a local caching DNS resolver on `127.0.0.1:53`
- **DNSCrypt-proxy**: Receives queries from Unbound and encrypts them via HTTP/3 to Quad9
- **WARP**: Routes your payload traffic anonymously while excluding local DNS queries

### File Structure

The project follows Flask best practices with a modular structure:

```
doh-switcher/
├── app/                      # Main application package
│   ├── services/            # Business logic layer
│   ├── utils/               # Utility functions
│   ├── routes.py           # Route handlers
│   └── models.py           # Data models
├── templates/               # Jinja2 templates
├── static/                  # CSS, JS, images
├── tests/                   # Unit tests
├── run.py                   # Application entry point
└── config.py               # Configuration
```

For detailed architecture documentation, see [ARCHITECTURE.md](ARCHITECTURE.md)

### Logging

The application logs all actions to `doh_manager.log` for troubleshooting and auditing purposes.

## Troubleshooting

### Service Not Running

If the service status shows "not running":

1. Check the Cloudflared service manually: `sudo systemctl status cloudflared`
2. Check logs: `sudo journalctl -u cloudflared`
3. Ensure prerequisites are installed: run `sudo ./install.sh` (it will install Cloudflared if needed), or consult the [Prerequisites guide](Prerequisites/README.md)
4. Try restarting the service: `sudo systemctl restart cloudflared`

### Failed Tests

If providers show "Failed" in testing:

1. Check your internet connection
2. Verify the DoH provider is operational
3. Ensure there's no firewall blocking the connection

### Permission Issues

The application requires root privileges to modify system service files. Always run with:

```bash
sudo python app.py
```

## Security Considerations

- The application requires root privileges to modify systemd service files
- All provider URLs are validated before use
- The web interface is only accessible from localhost by default
- Consider setting up basic authentication if exposing to a network

## License

[MIT License](LICENSE)

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Acknowledgments

- This project relies on Cloudflared by Cloudflare
- Thanks to all the public DoH providers for their services

---

**Note:** The installer automatically handles Cloudflared setup. Run `sudo ./install.sh`, or see the [Prerequisites guide](Prerequisites/README.md) for manual installation steps.

## Captive portal support

A small systemd timer checks connected Wi-Fi every 20 seconds. It resolves the Debian
connectivity endpoint through the Wi-Fi DHCP DNS and binds its HTTP probe to that
interface, so custom DNS and Tailscale cannot mask a login page. A redirect or login
response temporarily switches the system to Wi-Fi DNS. Timeouts and server failures
alone do not change DNS.

After login, the selected DNS returns once its resolver is reachable. Disconnecting
or changing Wi-Fi also restores it. Selecting another provider manually takes
precedence. Recovery state survives reboot. The existing DNS proxy and VPN services
are not stopped; a VPN blocking local portal traffic may need to be paused separately.

The **Wi-Fi Login** panel at http://localhost:5003 works without external JavaScript.
Its login button prepares network DNS and opens a plain HTTP page for portal
redirection. **Restore Selected DNS** ends the temporary mode immediately.
These actions accept only local requests with an anti-CSRF token.

Manual controls:

```bash
sudo /usr/local/sbin/doh-captive-portal --login
sudo /usr/local/sbin/doh-captive-portal --restore
sudo /usr/local/sbin/doh-captive-portal --status
journalctl -u doh-captive-portal.service -n 20
```

Requires NetworkManager, curl, dig and e2fsprogs (chattr/lsattr). NetworkManager uses
`dns=default` with `rc-manager=unmanaged`: it tracks network DNS without overwriting
the manager's resolver file. Current automatic detection targets Wi-Fi with IPv4
DHCP DNS. IPv6-only and portals that provide no DNS response need further support.
