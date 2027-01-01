"""Compare score fingerprints with a reference without comparing timings."""

import argparse
import json
from pathlib import Path


def verify(actual, reference):
    if set(actual) != set(reference) or not reference:
        raise ValueError("Expected exactly the reference systems")
    for system, record in actual.items():
        ref = reference[system]
        for field in ("a1", "locomo", "model", "revision"):
            if record["config"].get(field) != ref["config"].get(field):
                raise ValueError(f"{system}: {field} mismatch")
        if record["quality_sha256"] != ref["quality_sha256"]:
            raise ValueError(f"{system}: per-question scores differ")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("actual", type=Path)
    parser.add_argument(
        "--reference", type=Path, default=Path(__file__).with_name("reference.json")
    )
    args = parser.parse_args()
    verify(json.loads(args.actual.read_text()), json.loads(args.reference.read_text()))
    print("All reference score fingerprints match.")
