"""One thing of a place by its word: chair, stall, rickshaw. Its shape is made by hand, its two colours and its number are chosen for each film."""

import zlib

import numpy as np

import props_inside
import props_outside
from kit import Kit

NAMES = {"bin": "bin_"}


def maker(name):
    found = getattr(props_inside, NAMES.get(name, name), None) or getattr(props_outside, NAMES.get(name, name), None)
    if found is None:
        raise ValueError(f"There is no {name}.")
    return found


def build(name, one, two, seed=0, lit=False, line=.003, **more):
    """The Kit of one thing. seed: another one gives another pile of books or another heap of stones. more: w for the length of a cord, ajar for an open door."""
    kit = Kit(line)
    maker(name)(kit, one, two, np.random.default_rng(zlib.crc32(f"{name} {seed}".encode())), lit, **more)
    return kit
