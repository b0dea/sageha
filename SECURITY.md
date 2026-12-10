# Security

## Reporting a problem

Please report a vulnerability privately, through **Security → Report a vulnerability** on this
repository's GitHub page. Do not open a public issue for it.

Worth reporting: anything that leaks a token, an account id or a serial number (in logs,
diagnostics, repair messages or notifications), and anything that lets one person reach another
person's machine or account.

Problems in the vendor's own service or apps are the vendor's to fix; report those to Sage or
Breville.

## What this integration stores and sends

- Your password is used once to sign in and is not stored. Home Assistant stores a login token
  in its own configuration storage.
- The integration talks only to the vendor's own servers, with your own account.
- The diagnostics download removes serial numbers, names and network details. Check it before
  posting it anyway.
- Notifications carry the machine's name and state, and a tag derived from the serial number
  that does not contain it.

## Supported versions

Only the newest release gets fixes.
