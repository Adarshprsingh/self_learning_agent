"""Repeatable retrieval smoke evaluation using an isolated corpus."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agent import config, library

CASES = [
    ("sorting", "Merge sort divides arrays and merges sorted halves.", "merge sort"),
    ("trees", "Binary trees have left and right children.", "binary children"),
    (
        "biology",
        "Photosynthesis converts sunlight into chemical energy.",
        "photosynthesiss",
    ),
    (
        "math",
        "Pythagoras relates the legs and hypotenuse of a right triangle.",
        "hypotenuse",
    ),
    ("networks", "TCP retransmits lost packets.", "packets"),
    ("database", "SQLite transactions support rollback.", "sqlite rollback"),
]


def evaluate():
    ranks = []
    with (
        TemporaryDirectory() as directory,
        patch.object(config, "BASE_DIR", Path(directory)),
    ):
        for name, text, _ in CASES:
            library.ingest(name + ".txt", text.encode())
        for name, _, query in CASES:
            matches = library.search(query, 3)
            ranks.append(
                next(
                    (
                        i
                        for i, row in enumerate(matches, 1)
                        if row["name"] == name + ".txt"
                    ),
                    0,
                )
            )
    print(
        f"Queries: {len(ranks)} | Recall@3: {sum(bool(r) for r in ranks) / len(ranks):.2f} | MRR@3: {sum(1 / r for r in ranks if r) / len(ranks):.2f}"
    )
    return all(ranks)


if __name__ == "__main__":
    raise SystemExit(0 if evaluate() else 1)
