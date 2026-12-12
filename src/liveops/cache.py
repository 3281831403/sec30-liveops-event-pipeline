"""Bounded store for assembled event lists.

Keys are the request quadruple ``(at, level, region, take)``.  A stored list is
never handed out by reference: the store keeps its own deep-enough copy and
every read returns a fresh one, so a caller that rewrites what it received
cannot poison a later answer.  A capacity of zero keeps nothing and the resident
count never exceeds the cap, whatever order the keys arrive in.
"""

from __future__ import annotations

from collections import OrderedDict


def _copy(hits):
    return [dict(hit) for hit in hits]


class Shelf:
    """A small least-recently-used store with a resident cap."""

    def __init__(self, capacity=6):
        self.capacity = max(0, int(capacity))
        self._data = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key):
        if key in self._data:
            self.hits += 1
            self._data.move_to_end(key)
            return _copy(self._data[key])
        self.misses += 1
        return None

    def put(self, key, hits):
        if self.capacity <= 0:
            return
        self._data[key] = _copy(hits)
        self._data.move_to_end(key)
        while len(self._data) > self.capacity:
            self._data.popitem(last=False)

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

    def keys(self):
        return list(self._data)

    def __len__(self):
        return len(self._data)
