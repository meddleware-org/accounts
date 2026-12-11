# Security Policy

## Scope

This policy covers the image built here and the realm script:

- A configuration the realm script produces that is weaker than the README states: a password or email path in the browser flow, user verification not required, PKCE not enforced for a client, a secret written to git, to a log or to standard output other than the one-time operator password.
- An image that starts with a writable root filesystem requirement, runs as root, or carries a fixable critical or high vulnerability in what this repository adds.
- A flaw in the publishing workflow that lets an unsigned or unattested image be released.

It does not cover Keycloak itself (report to the [Keycloak project](https://www.keycloak.org/security)) or the services that use the provider.

## Security model

These properties are the point of this repository; a report that shows one violated is in scope and treated as high severity:

1. **No password or email path in the browser flow.** The realm script binds a passkey-first flow (user verification required, the key sign-in usernameless); a user has no password after `--finish`, and the platform's relying parties require `acr` `phr`, which a password never gives.
2. **Every client is as strict as its type allows.** No implicit or direct-access grant on a client that needs none, PKCE `S256` and exact `https` redirect URIs on every code-flow client, machine clients without redirects, secrets and keys supplied from the environment and never committed.
3. **The image runs unprivileged and read-only.** Non-root, a read-only root filesystem, build-time options only (the database vendor, health and metrics), every other setting a runtime option; the upstream image is pinned by digest and the build is scanned before it is signed.
4. **A release is signed and attested.** The publishing workflow signs the image and attests its provenance; an unsigned image is not deployable (the cluster's admission policy refuses it).
5. **The realm script is idempotent and its output is the realm.** Re-running it converges to what the files say; the files, not the console, are the source of truth.

## Reporting a vulnerability

Report privately through GitHub's "Report a vulnerability" (Security tab of this repository) or by email to the address in the organisation profile. Please include the version and the steps.
You will get an answer within seven days. Please do not open a public issue for a vulnerability.

## Supported versions

Until the platform's mainnet launch only the latest release is supported.

## Disclosure

Once a fix is released, a security advisory is published on the GitHub repository. Reporters may be credited by name unless they prefer to stay anonymous.
