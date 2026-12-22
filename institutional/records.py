"""Content identifiers and strict record decoding."""

import json
from hashlib import sha256


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def fingerprint(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(encoded.encode()).hexdigest()


def validate_records(records, allowed, fields):
    require(isinstance(records, dict), "Expected a JSON object keyed by identifier")
    extra = records.keys() - allowed
    require(not extra, f"Undeclared records: {sorted(extra)}")
    for key, record in records.items():
        require(
            isinstance(record, dict) and record.keys() == fields,
            f"{key}: expected fields {sorted(fields)}",
        )
        for field, value in record.items():
            if field == "value":
                require(
                    type(value) is int and -(2**53) < value < 2**53,
                    f"{key}: expected a safe integer value",
                )
            else:
                require(nonempty(value), f"{key}.{field}: expected nonempty text")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
