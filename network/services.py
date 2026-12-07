"""Shortest-route logic, kept apart from Django views so it is easy to test."""

import heapq
from collections import defaultdict

from .models import Edge, RouteQuery


LATENCY_DECIMALS = 6


def dijkstra(edges, source, destination):
    """Find the shortest route in a directed graph.

    edges: iterable of (from_name, to_name, latency) with latency > 0.
    Returns (total_latency, [node names]) or None if destination is unreachable.

    Routes are ranked by:
      1. total latency, rounded to 6 decimals so float noise such as
         12.5 + 10.9 = 23.400000000000002 cannot break a tie,
      2. fewer hops,
      3. the path's node names in alphabetical order.
    Every rank only grows as a path gets longer, so Dijkstra stays correct
    with this composite key, and the answer never depends on edge order.
    """
    graph = defaultdict(list)
    for src, dst, latency in edges:
        graph[src].append((dst, latency))

    def rank(cost, path):
        return (round(cost, LATENCY_DECIMALS), len(path) - 1, path)

    start = (source,)
    best = {source: rank(0.0, start)}   # best known rank for each node
    heap = [(rank(0.0, start), 0.0)]    # (rank, raw unrounded cost)

    while heap:
        current, cost = heapq.heappop(heap)
        path = current[2]
        node = path[-1]
        if current != best[node]:
            continue  # stale entry; a better route to this node was found
        if node == destination:
            return current[0], list(path)
        for neighbour, latency in graph[node]:
            new_cost = cost + latency
            candidate = rank(new_cost, path + (neighbour,))
            if neighbour not in best or candidate < best[neighbour]:
                best[neighbour] = candidate
                heapq.heappush(heap, (candidate, new_cost))

    return None


def find_shortest_route(source, destination):
    """Run Dijkstra over all stored edges; record the lookup if a path exists."""
    edges = Edge.objects.values_list('source__name', 'destination__name', 'latency')
    result = dijkstra(edges, source, destination)
    if result is None:
        return None

    total_latency, path = result
    RouteQuery.objects.create(
        source=source,
        destination=destination,
        total_latency=total_latency,
        path=path,
    )
    return total_latency, path
