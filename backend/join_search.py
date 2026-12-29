"""Path search over a table graph (tables are nodes, foreign keys are edges).
Pure Python with no database needed, so it is easy to test.
"""
import heapq
from collections import deque
from dataclasses import dataclass
from itertools import count
from typing import Dict, List
SAFE_COST = 1      # child -> parent (many-to-one): the number of rows does not grow
FANOUT_COST = 2    # parent -> child (one-to-many): rows can multiply, so totals may double count
MIN_EDGE_COST = SAFE_COST
INF = float("inf")
@dataclass(frozen=True)
class Edge:
    src: str
    dst: str
    cost: int
    src_cols: tuple
    dst_cols: tuple
    def on_clause(self):
        pairs = [f"{self.src}.{a} = {self.dst}.{b}" for a, b in zip(self.src_cols, self.dst_cols)]
        return " AND ".join(pairs)
Graph = Dict[str, List[Edge]]
@dataclass
class SearchResult:
    algorithm: str
    path: List[Edge]
    cost: int
    expanded: int
def add_relationship(graph, child, parent, child_cols, parent_cols):
    """A foreign key child.child_cols -> parent.parent_cols gives two directed edges."""
    graph.setdefault(child, []).append(Edge(child, parent, SAFE_COST, tuple(child_cols), tuple(parent_cols)))
    graph.setdefault(parent, []).append(Edge(parent, child, FANOUT_COST, tuple(parent_cols), tuple(child_cols)))
def hop_distances(graph, goal):
    """Fewest joins from every table to the goal (every edge has a reverse edge)."""
    hops = {goal: 0}
    queue = deque([goal])
    while queue:
        node = queue.popleft()
        for edge in graph.get(node, []):
            if edge.dst not in hops:
                hops[edge.dst] = hops[node] + 1
                queue.append(edge.dst)
    return hops
def _rebuild(came, goal):
    path = []
    node = goal
    while came[node] is not None:
        edge = came[node]
        path.append(edge)
        node = edge.src
    path.reverse()
    return path
def bfs(graph, start, goal):
    """Breadth-first search: fewest joins, ignores cost."""
    came = {start: None}
    queue = deque([start])
    expanded = 0
    while queue:
        node = queue.popleft()
        expanded += 1
        if node == goal:
            path = _rebuild(came, goal)
            return SearchResult("BFS", path, sum(e.cost for e in path), expanded)
        for edge in graph.get(node, []):
            if edge.dst not in came:
                came[edge.dst] = edge
                queue.append(edge.dst)
    return None
def _best_first(graph, start, goal, heuristic, name):
    tie = count()
    best_g = {start: 0}
    came = {start: None}
    heap = [(heuristic(start), 0, next(tie), start)]
    closed = set()
    expanded = 0
    while heap:
        _f, g, _t, node = heapq.heappop(heap)
        if node in closed:
            continue
        closed.add(node)
        expanded += 1
        if node == goal:
            return SearchResult(name, _rebuild(came, goal), g, expanded)
        for edge in graph.get(node, []):
            new_g = g + edge.cost
            if new_g < best_g.get(edge.dst, INF):
                h = heuristic(edge.dst)
                if h == INF:
                    continue
                best_g[edge.dst] = new_g
                came[edge.dst] = edge
                heapq.heappush(heap, (new_g + h, new_g, next(tie), edge.dst))
    return None
def ucs(graph, start, goal):
    """Uniform-cost search: cheapest path, no heuristic."""
    return _best_first(graph, start, goal, lambda node: 0, "UCS")
def astar(graph, start, goal):
    """A*: cheapest path, guided by h(n) = fewest joins left x the cheapest edge cost.
    This never overestimates the true cost, so the path found is optimal.
    """
    hops = hop_distances(graph, goal)
    if start not in hops:
        return None
    def h(node):
        return hops[node] * MIN_EDGE_COST if node in hops else INF
    return _best_first(graph, start, goal, h, "A*")
def connect_tables(graph, tables):
    """Greedy join tree: attach each extra table to the tree so far by the cheapest A* path.
    Returns (edges, total_cost, expanded), or None if some table cannot be reached.
    """
    tables = list(dict.fromkeys(tables))
    if not tables:
        return [], 0, 0
    connected = {tables[0]}
    edges, seen = [], set()
    expanded = 0
    for target in tables[1:]:
        if target in connected:
            continue
        best = None
        for source in sorted(connected):
            result = astar(graph, source, target)
            if result is None:
                continue
            expanded += result.expanded
            if best is None or result.cost < best.cost:
                best = result
        if best is None:
            return None
        for edge in best.path:
            key = frozenset({(edge.src, edge.src_cols), (edge.dst, edge.dst_cols)})
            if key not in seen:
                seen.add(key)
                edges.append(edge)
            connected.add(edge.dst)
        connected.add(target)
    return edges, sum(e.cost for e in edges), expanded