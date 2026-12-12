#!/usr/bin/env python3
"""Verify (or compute) the HMAC-SHA512 of a Paymob Accept transaction callback.

Standard library only. The HMAC secret is read from an environment variable,
never from argv (argv leaks into process listings and shell history).

Usage:
  PAYMOB_HMAC_SECRET=... python3 paymob_hmac.py verify \
      --kind processed --hmac <hex> --payload body.json
  PAYMOB_HMAC_SECRET=... python3 paymob_hmac.py sign --kind processed --payload body.json

--kind processed : server-to-server POST callback (JSON, nested: obj.id, obj.order.id ...)
--kind response  : browser redirect GET callback (flat query params, as a JSON object)
--payload -      : read JSON from stdin

Exit codes: 0 valid or signed, 1 invalid signature or payload, 2 usage/config error.
"""
import argparse
import hashlib
import hmac
import json
import os
import sys
from decimal import Decimal

MAX_PAYLOAD_BYTES = 1024 * 1024

# Order is fixed by Paymob: lexicographic by key path (so it is also sorted).
# Hardcode it; never rebuild it from whatever keys happen to arrive.
FIELDS = (
    "amount_cents",
    "created_at",
    "currency",
    "error_occured",  # sic: Paymob's spelling
    "has_parent_transaction",
    "id",
    "integration_id",
    "is_3d_secure",
    "is_auth",
    "is_capture",
    "is_refunded",
    "is_standalone_payment",
    "is_voided",
    "order.id",
    "owner",
    "pending",
    "source_data.pan",
    "source_data.sub_type",
    "source_data.type",
    "success",
)

# Flat (GET response callback) spellings that have been seen for nested keys.
_FLAT_ALIASES = {
    "order.id": ("order.id", "order_id", "order"),
    "source_data.pan": ("source_data.pan", "source_data_pan"),
    "source_data.sub_type": ("source_data.sub_type", "source_data_sub_type"),
    "source_data.type": ("source_data.type", "source_data_type"),
}


class PaymobError(ValueError):
    """Payload is malformed or configuration is unsafe."""


def _reject_duplicate_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise PaymobError("duplicate key: " + str(key))
        obj[key] = value
    return obj


def _load_json(raw):
    try:
        return json.loads(raw, parse_float=Decimal, object_pairs_hook=_reject_duplicate_keys)
    except json.JSONDecodeError as exc:
        raise ValueError(str(exc)) from exc


def _norm(value):
    """Render a value the way Paymob concatenates it."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _dig(data, path):
    cur = data
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            raise KeyError(path)
        cur = cur[part]
    return cur


def extract_obj(payload):
    """Accept either the full POST body ({"obj": {...}}) or the obj itself."""
    if isinstance(payload, dict) and isinstance(payload.get("obj"), dict):
        typ = payload.get("type")
        if typ is not None and typ != "TRANSACTION":
            raise PaymobError("unsupported type: " + str(typ))
        return payload["obj"]
    return payload


def build_string(obj, kind="processed"):
    if kind not in ("processed", "response"):
        raise PaymobError("kind must be 'processed' or 'response'")
    if not isinstance(obj, dict):
        raise PaymobError("payload must be a JSON object")
    parts = []
    for field in FIELDS:
        try:
            if kind == "processed":
                value = _dig(obj, field)
            else:
                values = [obj[name] for name in _FLAT_ALIASES.get(field, (field,)) if name in obj]
                if not values:
                    raise KeyError(field)
                value = values[0]
                if any(type(other) is not type(value) or other != value or
                       _norm(other) != _norm(value) for other in values[1:]):
                    raise PaymobError("conflicting aliases for field: " + field)
        except KeyError:
            raise PaymobError("missing field: " + field) from None
        parts.append(_norm(value))
    return "".join(parts)


def compute_hmac(secret, obj, kind="processed"):
    if not secret:
        # An empty key makes the HMAC computable by anyone. Fail closed.
        raise PaymobError("HMAC secret is empty")
    message = build_string(obj, kind).encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha512).hexdigest()


def verify(secret, obj, received_hmac, kind="processed"):
    """True only if the callback is authentic. Never raises on a bad signature."""
    if not isinstance(received_hmac, str):
        return False
    received = received_hmac.strip()
    if len(received) != 128 or any(c not in "0123456789abcdefABCDEF" for c in received):
        return False
    received = received.lower()
    try:
        expected = compute_hmac(secret, obj, kind)
    except (PaymobError, UnicodeError):  # UnicodeError: a lone surrogate in the JSON text cannot be encoded
        return False
    return hmac.compare_digest(expected.encode("ascii"), received.encode("ascii"))


def _load(path):
    if path == "-":
        raw = sys.stdin.buffer.read(MAX_PAYLOAD_BYTES + 1)
    else:
        with open(path, "rb") as fh:
            raw = fh.read(MAX_PAYLOAD_BYTES + 1)
    if len(raw) > MAX_PAYLOAD_BYTES:
        raise PaymobError("payload exceeds %d bytes" % MAX_PAYLOAD_BYTES)
    return extract_obj(_load_json(raw.decode("utf-8")))


def main(argv=None):
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            if _stream.isatty():
                _stream.reconfigure(errors="backslashreplace")
            else:  # pipes and files: always UTF-8, so Arabic reads the same everywhere
                _stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("verify", "sign"))
    ap.add_argument("--kind", choices=("processed", "response"), default="processed")
    ap.add_argument("--payload", required=True, help="JSON file or - for stdin")
    ap.add_argument("--hmac", help="received hmac (verify only)")
    ap.add_argument("--secret-env", default="PAYMOB_HMAC_SECRET")
    args = ap.parse_args(argv)

    secret = os.environ.get(args.secret_env, "")
    if not secret:
        print(json.dumps({"ok": False, "error": "secret env var %s is empty" % args.secret_env}))
        return 2
    try:
        obj = _load(args.payload)
        if args.command == "sign":
            print(compute_hmac(secret, obj, args.kind))
            return 0
        if not args.hmac:
            print(json.dumps({"ok": False, "error": "--hmac is required for verify"}))
            return 2
        ok = verify(secret, obj, args.hmac, args.kind)
        print(json.dumps({"ok": ok}))
        return 0 if ok else 1
    except (PaymobError, ValueError, OSError) as exc:  # ValueError covers bad JSON and unencodable text
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
