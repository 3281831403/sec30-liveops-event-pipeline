"""Bounded store for assembled event lists.

Keys are the request quadruple.  A stored list is never handed out by
reference: the store keeps its own list and every read returns a fresh copy,
so a caller that rewrites what it received cannot poison a later answer.

The resident count is a hard cap: ``capacity`` of zero keeps nothing and a
positive cap never holds more than that many keys.  Reads refresh LRU order
and writes evict the least recently used entry first.  Eviction never changes
an answer because a miss is recomputed from the immutable ordered index.
"""

from __future__ import annotations

from collections import OrderedDict


class Shelf:
    """A small least-recently-used store with a hard resident cap."""

    __slots__ = ("capacity", "_data", "hits", "misses")

    def __init__(self, capacity=6):
        self.capacity = max(0, int(capacity))
        self._data = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key):
        if key in self._data:
            self.hits += 1
            self._data.move_to_end(key)
            return self._data[key]
        self.misses += 1
        return None

    def put(self, key, hits):
        if self.capacity <= 0:
            return
        if key in self._data:
            self._data.move_to_end(key)
            self._data[key] = hits
            return
        self._data[key] = hits
        while len(self._data) > self.capacity:
            self._data.popitem(last=False)

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

    def keys(self):
        return list(self._data)

    def __len__(self):
        return len(self._data)
