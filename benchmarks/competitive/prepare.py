"""Explicit download step, separate from scoring. Run from the checkout."""

import argparse
import hashlib
from pathlib import Path
from urllib.request import urlopen

from .run import LOCOMO, MODEL, REV, checked

URL = "https://raw.githubusercontent.com/snap-research/locomo/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/data/locomo10.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--locomo", type=Path, help="Optional output file for the CC BY-NC 4.0 dataset"
    )
    args = parser.parse_args()
    if args.locomo:
        if args.locomo.exists():
            checked(args.locomo, LOCOMO)
        else:
            with urlopen(URL, timeout=60) as stream:
                data = stream.read(32 * 1024 * 1024)
            if hashlib.sha256(data).hexdigest() != LOCOMO:
                raise ValueError("Upstream LoCoMo bytes changed")
            with args.locomo.open("xb") as target:
                target.write(data)
    from huggingface_hub import snapshot_download

    snapshot_download(
        MODEL,
        revision=REV,
        allow_patterns=[
            "config.json",
            "model.safetensors",
            "tokenizer.json",
            "tokenizer_config.json",
            "special_tokens_map.json",
            "vocab.txt",
        ],
    )


if __name__ == "__main__":
    main()
