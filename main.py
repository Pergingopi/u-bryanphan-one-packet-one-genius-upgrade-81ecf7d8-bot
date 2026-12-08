#!/usr/bin/env python3
"""One Packet, One Genius Upgrade — make.fun entry.

Writes a single vivid sentence to ``/output/entry.txt`` naming the one
real-world upgrade that lifts a packet of instant noodles toward a
restaurant bowl: a spoonful of black-garlic oil (mayu), the inky,
smoky ramen-shop condiment that turns the broth glossy, fragrant and
suddenly serious.

Pure standard library. The program takes no arguments, uses no
network, and never removes the output directory or anything in it
except its own leftover temp files.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

# One sentence, 179 characters, 179 bytes.
SENTENCE = (
    "Finish the bowl with a spoonful of inky black-garlic oil, its smoky "
    "bitterness curling through the broth as the noodles drink it in, "
    "glossy, fragrant, suddenly ramen-shop serious."
)

CHAR_LIMIT = 180
FILENAME = "entry.txt"
SCRATCH_PREFIX = "entry.txt.tmp"
WANTED_MODE = 0o644


@dataclass(frozen=True)
class Verdict:
    """Outcome of a gate check, with the reason when it fails."""

    passes: bool
    reason: str = ""


class BrokenEntry(Exception):
    """The sentence or the output directory cannot be used."""


def judge_sentence(text: str) -> Verdict:
    """Apply the bounty gate to the sentence, most basic rule first."""
    if not text.strip():
        return Verdict(False, "entry is blank")
    if len(text) > CHAR_LIMIT:
        return Verdict(False, f"entry is {len(text)} characters, over the cap")
    if any(mark in text for mark in ("\n", "\r")):
        return Verdict(False, "entry must be one line")
    if text.count(".") != 1 or not text.rstrip().endswith("."):
        return Verdict(False, "entry must be exactly one sentence")
    return Verdict(True)


def pick_directory() -> Path:
    """The harness may redirect output; otherwise the standard /output."""
    chosen = os.environ.get("MAKEFUN_OUTPUT_DIR", "").strip()
    return Path(chosen) if chosen else Path("/output")


class Publisher:
    """Publishes the sentence file atomically inside a directory."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def discard_leftovers(self) -> None:
        """Drop scratch files an earlier interrupted run left behind."""
        if not self.directory.is_dir():
            return
        for item in self.directory.iterdir():
            if item.name.startswith(SCRATCH_PREFIX) and item.is_file():
                try:
                    item.unlink()
                except OSError:
                    pass

    def place(self, payload: bytes) -> Path:
        """Write via a scratch file in the same directory, then rename."""
        self.directory.mkdir(parents=True, exist_ok=True)
        self.discard_leftovers()
        scratch = self.directory / f"{SCRATCH_PREFIX}{os.getpid()}"
        try:
            with open(scratch, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            scratch.chmod(WANTED_MODE)
            target = self.directory / FILENAME
            os.replace(scratch, target)
        except BaseException:
            try:
                scratch.unlink()
            except OSError:
                pass
            raise
        return self.directory / FILENAME

    def confirm(self, target: Path, payload: bytes) -> None:
        """Read the published file back and check bytes plus mode."""
        if target.read_bytes() != payload:
            raise BrokenEntry("published file differs from the sentence")
        if target.stat().st_mode & 0o777 != WANTED_MODE:
            raise BrokenEntry(f"published file mode is not {WANTED_MODE:03o}")


def run() -> int:
    verdict = judge_sentence(SENTENCE)
    if not verdict.passes:
        print(f"entry rejected: {verdict.reason}", file=sys.stderr)
        return 1
    payload = SENTENCE.encode("utf-8")
    publisher = Publisher(pick_directory())
    try:
        target = publisher.place(payload)
        publisher.confirm(target, payload)
    except (OSError, BrokenEntry) as problem:
        print(f"could not publish entry: {problem}", file=sys.stderr)
        return 1
    print(f"wrote {target}: {len(SENTENCE)} characters, "
          f"{len(SENTENCE.split())} words, {len(payload)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
