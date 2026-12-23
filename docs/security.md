# Security model and deployment boundary

## Threat model

Assume the public dashboard can be visited by untrusted users and that a browser-side bug may occur. The web tier must not have a path to execute commands or control the host.

## Required separation

- The collector runs as the dedicated `vps-status` account.
- Apache runs as its normal service account (commonly `www-data`).
- The collector writes a sanitized snapshot to `/var/lib/vps-status-public`.
- The public directory is owned by `vps-status:www-data`, mode `0750`.
- Published JSON files are mode `0640`; Apache can read but cannot write.
- Collector state and configuration remain outside the public directory.
- Apache must not be a member of the collector's private group.
- No Docker socket, cloud credentials, SSH keys, or shell-control endpoint is exposed to Apache.

## Public data allowlist

The initial preview publishes display name, optional hostname (disabled by default), architecture, kernel release, CPU, memory, root filesystem, uptime, and primary-interface counters/rates.

It deliberately omits IP addresses, account names, process details, command lines, environment variables, filesystem source paths, Docker metadata, and cloud credentials.

Before making the dashboard public, review the snapshot JSON itself. A public dashboard makes every published value available to anyone.

## systemd restrictions

The service is a oneshot collector and does not open a listening socket. It has no Linux capabilities, cannot write outside its explicit state/public output paths, and has common systemd hardening options enabled. Validate these restrictions on each supported distribution; do not weaken them silently if a host's systemd version lacks a directive.

## Apache

Serve only the static `web/` directory and the single published JSON snapshot through a dedicated Alias. Disable directory indexes, CGI, SSI, and overrides. Do not configure PHP or a server-side API for this project.

Recommended response headers include:
- Content-Security-Policy with scripts/styles restricted to self
- X-Content-Type-Options: nosniff
- Referrer-Policy: no-referrer
- Permissions-Policy disabling unused browser capabilities
- Strict-Transport-Security only after HTTPS is correctly configured

## Not a guarantee

Static read-only design reduces the attack surface; it does not guarantee that Apache, the operating system, or the host is vulnerability-free. Keep the OS and Apache patched, use HTTPS, and avoid publishing sensitive operational details.
