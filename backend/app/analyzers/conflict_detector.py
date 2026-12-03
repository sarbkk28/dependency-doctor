"""Module B (part 2): cycle detection on the resolved graph.

Version conflicts are found during resolution (graph_builder), because they
depend on which versions get picked. Cycles are a pure graph property, so they
are found here with a classic three-colour DFS:

  WHITE = not visited, GRAY = on the current DFS path, BLACK = finished.
  Reaching a GRAY node means we walked back into our own path: a cycle.
"""
from .entities import ROOT, Edge

WHITE, GRAY, BLACK = 0, 1, 2


def build_adjacency(edges: list[Edge]) -> dict[str, list[str]]:
    adj: dict[str, list[str]] = {}
    for e in edges:
        adj.setdefault(e.parent, []).append(e.child)
        adj.setdefault(e.child, [])
    return adj


def find_cycles(edges: list[Edge]) -> list[list[str]]:
    adj = build_adjacency(edges)
    color = {n: WHITE for n in adj}
    path: list[str] = []
    cycles: list[list[str]] = []

    def dfs(node: str) -> None:
        color[node] = GRAY
        path.append(node)
        for nxt in adj[node]:
            if color[nxt] == GRAY:                      # back edge -> cycle
                cycles.append(path[path.index(nxt):] + [nxt])
            elif color[nxt] == WHITE:
                dfs(nxt)
        path.pop()
        color[node] = BLACK

    for n in adj:
        if color[n] == WHITE:
            dfs(n)
    return cycles


def dependency_tree(edges: list[Edge], start: str = ROOT) -> list[tuple[int, Edge, bool]]:
    """Flatten the graph into (indent, edge, already_shown) rows for printing.
    A subtree is expanded only the first time its package appears."""
    children: dict[str, list[Edge]] = {}
    for e in edges:
        children.setdefault(e.parent, []).append(e)
    rows: list[tuple[int, Edge, bool]] = []
    seen: set[str] = set()

    def walk(node: str, depth: int) -> None:
        for e in children.get(node, []):
            again = e.child in seen
            rows.append((depth, e, again))
            if not again:
                seen.add(e.child)
                walk(e.child, depth + 1)

    walk(start, 0)
    return rows
