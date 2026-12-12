"""Offline test of the realm baseline and the drift report in realm/apply.py (FU-0264): no Keycloak, no network.

The Keycloak admin API is replaced by a small in-memory fake, so the test proves what the script would send and report:
a matching realm is clean, each drifted setting is named, a dry run writes nothing, and the rebuild holds the realm closed.
Run: python3 tests/baseline-test.py"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("apply_realm", os.path.join(os.path.dirname(HERE), "realm", "apply.py"))
apply = importlib.util.module_from_spec(spec)
spec.loader.exec_module(apply)

failures = []


def check(label, condition):
    """Print one result and remember a failure."""
    print(("  ok    " if condition else "  FAIL  ") + label)
    if not condition:
        failures.append(label)


class Fake:
    """A tiny realm: the representation, the flows, the clients, the events config and the roles; every write is recorded."""

    def __init__(self):
        """A realm that matches the baseline and the flows."""
        self.realm = {**apply.BASELINE, "browserFlow": apply.FLOW, "browserSecurityHeaders": {"contentSecurityPolicy": apply.CSP}}
        self.flows = [{"alias": apply.FLOW, "id": "f1"}, {"alias": apply.OTP_FLOW, "id": "f2"}]
        self.clients = [{"id": "c1", "clientId": c, "directAccessGrantsEnabled": False, "enabled": c not in ("account", "account-console")} for c in apply.BUILTIN_CLIENTS + ("account", "account-console")]
        self.events = {"eventsEnabled": True, "eventsExpiration": apply.EVENT_DAYS * 86400, "enabledEventTypes": list(apply.EVENT_TYPES)}
        self.roles = [{"name": n} for n in apply.ROLES]
        self.writes = []

    def api(self, method, path, body=None, allow=()):
        """Answer the reads the script makes and record every write."""
        if method != "GET":
            self.writes.append((method, path))
            return None
        if path.endswith("/authentication/flows"):
            return self.flows
        if path.endswith("/events/config"):
            return self.events
        if path.endswith("/roles"):
            return self.roles
        if "/clients?clientId=" in path:
            wanted = path.split("clientId=")[1]
            return [c for c in self.clients if c["clientId"] == wanted]
        return self.realm


# A realm that matches the baseline, the flows, the events and the roles is clean, and reading it writes nothing.
fake = Fake()
apply.api = fake.api
check("a realm that matches is clean", apply.drift() == [])
check("a clean dry run writes nothing", fake.writes == [])

# Each drifted baseline setting is named in exactly one line, and finding it never writes.
for key, bad in (("registrationAllowed", True), ("resetPasswordAllowed", True), ("bruteForceProtected", False), ("ssoSessionMaxLifespan", 864000), ("accessTokenLifespan", 3600)):
    fake = Fake()
    apply.api = fake.api
    fake.realm[key] = bad
    found = apply.drift()
    check(f"drift in {key} is named", len(found) == 1 and key in found[0])
    check(f"drift in {key} writes nothing", fake.writes == [])

# A missing key is a default, and defaults are what the baseline replaces.
fake = Fake()
apply.api = fake.api
del fake.realm["failureFactor"]
check("a missing baseline key is drift", any("failureFactor" in d for d in apply.drift()))

# The password grant on a built-in client is drift, and ensure_builtin_clients writes the one PUT that switches it off.
fake = Fake()
apply.api = fake.api
fake.clients[0]["directAccessGrantsEnabled"] = True
check("the password grant on a built-in client is drift", any("password grant" in d for d in apply.drift()))
fake.writes.clear()
apply.ensure_builtin_clients()
check("ensure_builtin_clients switches the grant off", fake.writes == [("PUT", "/realms/" + apply.REALM + "/clients/c1")])

# The realm must sign in with the passkey-first flow, not the built-in one.
fake = Fake()
apply.api = fake.api
fake.realm["browserFlow"] = "browser"
check("a realm on the built-in browser flow is drift", any("browserFlow" in d for d in apply.drift()))
# The account console client stays disabled.
fake = Fake()
apply.api = fake.api
fake.clients[2]["enabled"] = True
check("an enabled account console is drift", any("is enabled" in d for d in apply.drift()))
# A role the platform maps to an application role must exist.
fake = Fake()
apply.api = fake.api
fake.roles = []
check("a missing role is drift", any("role" in d for d in apply.drift()))
# The Content-Security-Policy the script owns must be the one the realm sends.
fake = Fake()
apply.api = fake.api
fake.realm["browserSecurityHeaders"]["contentSecurityPolicy"] = "default-src *"
check("a changed content security policy is drift", any("contentSecurityPolicy" in d for d in apply.drift()))

# The values themselves are a decision: pin the ones that close doors.
check("the baseline closes registration and password reset", apply.BASELINE["registrationAllowed"] is False and apply.BASELINE["resetPasswordAllowed"] is False)
check("the baseline turns brute-force protection on", apply.BASELINE["bruteForceProtected"] is True)
check("the baseline is JSON-serialisable", json.dumps(apply.BASELINE))

print(f"{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
