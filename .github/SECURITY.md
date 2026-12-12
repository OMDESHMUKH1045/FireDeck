# Security and privacy

FireDeck is intended for a trusted local network. Never expose an ADB TCP endpoint to the internet. Every device operation uses `adb -s` with the selected serial, validated arguments and timeouts. Python subprocess calls use argument arrays without host `shell=True`. Remote file operations are restricted to `/sdcard`; path traversal is rejected, rename checks for an existing destination, and delete is nonrecursive with a UI confirmation.

Application uninstall and force stop are allowed only for packages reported as user-installed; both require confirmation. FireDeck has no firmware flashing, bootloader unlock, root, partition write or downgrade feature. The connected device remains locked with green Verified Boot.

Profiles are saved mode 0600 in the XDG config directory. Telemetry is stored locally in SQLite under XDG data. Screenshots, recordings, APKs, logs, diagnostic exports and local databases are excluded from Git by default. No account passwords, Google/Amazon credentials or cloud telemetry are collected.

Log display and exports redact common tokens, URLs, email addresses, IPs and MAC addresses. Pattern redaction is best effort; review any export before sharing. A security issue should be reported privately through GitHub's **Report a vulnerability** feature after repository publication. Do not attach secrets or raw personal logs to a public issue.

FireDeck is an independent project and is not affiliated with or endorsed by Amazon or Google.
