#!/usr/bin/env python3
"""Verify a Fawry Server Notification V2 signature (plain SHA-256, key appended).

Standard library only. The secure key is read from an environment variable.

IMPORTANT: the default field order below comes from secondary sources
(open-source validators that agree with each other), not from a Fawry page we
could fetch. Confirm it against the notification section of your own Fawry
merchant documentation and, if it differs, pass --order. See references/fawry.md.

Usage:
  FAWRY_SECURE_KEY=... python3 fawry_signature.py verify --payload body.json
  FAWRY_SECURE_KEY=... python3 fawry_signature.py sign   --payload body.json
  ... --order fawryRefNumber,merchantRefNumber,paymentAmount,... (override)

Exit codes: 0 valid or signed, 1 invalid signature or payload, 2 usage/config error.
"""
import argparse
import hashlib
import hmac
import json
import os
import sys
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

MAX_PAYLOAD_BYTES = 1024 * 1024

DEFAULT_ORDER = (
    "fawryRefNumber",
    "merchantRefNumber",
    "paymentAmount",
    "orderAmount",
    "orderStatus",
    "paymentMethod",
    "paymentRefrenceNumber",  # sic: Fawry's spelling
)

# paymentRefrenceNumber is absent on order-creation notifications and then signs
# as empty. Every other default field must be present, or the payload is rejected
# (otherwise moving a value between adjacent empty fields would go unnoticed).
OPTIONAL_FIELDS = {"paymentRefrenceNumber"}

AMOUNT_FIELDS = {"paymentAmount", "orderAmount", "fawryFees", "shippingFees"}

# Same field, different spellings across Fawry endpoints and SDKs.
ALIASES = {
    "merchantRefNumber": ("merchantRefNumber", "merchantRefNum"),
    "paymentRefrenceNumber": ("paymentRefrenceNumber", "paymentReferenceNumber"),
    "fawryRefNumber": ("fawryRefNumber", "referenceNumber"),
}
ALIAS_GROUPS = {alias: names for names in ALIASES.values() for alias in names}


class FawryError(ValueError):
    pass


def _reject_duplicate_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise FawryError("duplicate key: " + str(key))
        obj[key] = value
    return obj


def _load_json(raw):
    try:
        return json.loads(raw, parse_float=Decimal, object_pairs_hook=_reject_duplicate_keys)
    except json.JSONDecodeError as exc:
        raise ValueError(str(exc)) from exc


def money(value):
    """Two-decimal string. '152' -> '152.00', 152.5 -> '152.50', '' -> ''."""
    if value is None or value == "":
        return ""
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise FawryError("not a number: %r" % (value,))
    try:
        exact = Decimal(str(value))
        rounded = exact.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        raise FawryError("not a number: %r" % (value,)) from None
    if rounded != exact:
        raise FawryError("amount has more than two decimals: %r" % (value,))
    return str(rounded)


def _field(payload, name):
    values = [payload[key] for key in ALIAS_GROUPS.get(name, (name,)) if key in payload]
    first = values[0] if values else None
    if any(type(other) is not type(first) or other != first or
           str(other) != str(first) for other in values[1:]):
        raise FawryError("conflicting aliases for field: " + name)
    value = first if name in ALIASES else payload.get(name)
    if value is None:
        value = ""
    if name in AMOUNT_FIELDS:
        text = money(value)
    elif isinstance(value, (dict, list, bool)):
        raise FawryError("field %s must be a string or number" % name)
    else:
        text = str(value)
    if text == "" and name not in OPTIONAL_FIELDS:
        raise FawryError("missing field: " + name)
    return text


def build_string(payload, secure_key, order=DEFAULT_ORDER):
    if not secure_key:
        raise FawryError("secure key is empty")
    if not isinstance(payload, dict):
        raise FawryError("payload must be a JSON object")
    return "".join(_field(payload, name) for name in order) + secure_key


def compute_signature(payload, secure_key, order=DEFAULT_ORDER):
    return hashlib.sha256(build_string(payload, secure_key, order).encode("utf-8")).hexdigest()


def verify(payload, secure_key, order=DEFAULT_ORDER, received=None):
    if received is None and isinstance(payload, dict):
        received = payload.get("messageSignature") or payload.get("signature")
    if not isinstance(received, str):
        return False
    received = received.strip()
    if len(received) != 64 or any(c not in "0123456789abcdefABCDEF" for c in received):
        return False
    received = received.lower()
    try:
        expected = compute_signature(payload, secure_key, order)
    except (FawryError, UnicodeError):
        return False
    return hmac.compare_digest(expected.encode("ascii"), received.encode("ascii"))


def main(argv=None):
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            if _stream.isatty():
                _stream.reconfigure(errors="backslashreplace")
            else:  # pipes and files: always UTF-8, so Arabic reads the same everywhere
                _stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("verify", "sign"))
    ap.add_argument("--payload", required=True, help="JSON file or - for stdin")
    ap.add_argument("--order", help="comma-separated field order override")
    ap.add_argument("--secret-env", default="FAWRY_SECURE_KEY")
    args = ap.parse_args(argv)

    key = os.environ.get(args.secret_env, "")
    if not key:
        print(json.dumps({"ok": False, "error": "secret env var %s is empty" % args.secret_env}))
        return 2
    order = tuple(s.strip() for s in args.order.split(",")) if args.order else DEFAULT_ORDER
    try:
        if args.payload == "-":
            raw = sys.stdin.buffer.read(MAX_PAYLOAD_BYTES + 1)
        else:
            with open(args.payload, "rb") as fh:
                raw = fh.read(MAX_PAYLOAD_BYTES + 1)
        if len(raw) > MAX_PAYLOAD_BYTES:
            raise FawryError("payload exceeds %d bytes" % MAX_PAYLOAD_BYTES)
        payload = _load_json(raw.decode("utf-8"))
        if args.command == "sign":
            print(compute_signature(payload, key, order))
            return 0
        ok = verify(payload, key, order)
        print(json.dumps({"ok": ok}))
        return 0 if ok else 1
    except (FawryError, ValueError, OSError) as exc:  # ValueError covers bad JSON and unencodable text
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
