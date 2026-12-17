"""Disjoint-set (Union-Find) data structure for grouping must-sit-together guests."""

from __future__ import annotations


class UnionFind:
    """Tracks connected components of guests that must sit together."""

    def __init__(self, items: list[str] | tuple[str, ...]) -> None:
        self._parent: dict[str, str] = {item: item for item in items}
        self._rank: dict[str, int] = {item: 0 for item in items}

    def find(self, item: str) -> str:
        """Return the canonical representative for ``item`` with path compression."""
        root = item
        while self._parent[root] != root:
            root = self._parent[root]

        current = item
        while current != root:
            nxt = self._parent[current]
            self._parent[current] = root
            current = nxt
        return root

    def union(self, a: str, b: str) -> str:
        """Merge the sets containing ``a`` and ``b`` and return the new root."""
        root_a = self.find(a)
        root_b = self.find(b)
        if root_a == root_b:
            return root_a

        rank_a = self._rank[root_a]
        rank_b = self._rank[root_b]
        if rank_a < rank_b:
            self._parent[root_a] = root_b
            return root_b
        if rank_a > rank_b:
            self._parent[root_b] = root_a
            return root_a

        self._parent[root_b] = root_a
        self._rank[root_a] += 1
        return root_a

    def groups(self) -> list[list[str]]:
        """Return all disjoint groups preserving insertion order of items."""
        grouped: dict[str, list[str]] = {}
        for item in self._parent:
            root = self.find(item)
            grouped.setdefault(root, []).append(item)
        return list(grouped.values())
