from network.services import dijkstra

EDGES = [
    ('A', 'B', 12.5),
    ('B', 'D', 10.9),
    ('A', 'D', 30.0),
    ('B', 'C', 10.1),
]


def test_prefers_cheaper_multi_hop_route_over_direct_edge():
    assert dijkstra(EDGES, 'A', 'D') == (23.4, ['A', 'B', 'D'])


def test_single_hop():
    assert dijkstra(EDGES, 'B', 'C') == (10.1, ['B', 'C'])


def test_edges_are_directed():
    assert dijkstra(EDGES, 'D', 'A') is None


def test_unreachable_node():
    assert dijkstra(EDGES, 'C', 'D') is None


def test_isolated_node_with_no_edges():
    assert dijkstra(EDGES, 'A', 'Z') is None


def test_same_source_and_destination():
    assert dijkstra(EDGES, 'A', 'A') == (0.0, ['A'])


def test_cycle_does_not_loop_forever():
    edges = [('A', 'B', 1), ('B', 'A', 1), ('B', 'C', 5)]
    assert dijkstra(edges, 'A', 'C') == (6, ['A', 'B', 'C'])


def test_equal_latency_tie_goes_to_fewer_hops():
    # Two hops of 23.4 total vs one direct edge of 23.4.
    edges = [('A', 'B', 12.5), ('B', 'D', 10.9), ('A', 'D', 23.4)]
    assert dijkstra(edges, 'A', 'D') == (23.4, ['A', 'D'])


def test_fewer_hops_wins_whatever_order_edges_were_added():
    edges = [('A', 'D', 23.4), ('A', 'B', 12.5), ('B', 'D', 10.9)]
    assert dijkstra(edges, 'A', 'D') == (23.4, ['A', 'D'])
    assert dijkstra(list(reversed(edges)), 'A', 'D') == (23.4, ['A', 'D'])


def test_float_noise_does_not_break_a_tie():
    # 0.1 + 0.2 = 0.30000000000000004 in floating point; it still ties with 0.3.
    edges = [('A', 'B', 0.1), ('B', 'C', 0.2), ('A', 'X', 0.15), ('X', 'C', 0.15)]
    # Both 2 hops, both 0.3 after rounding -> alphabetical: A,B,C beats A,X,C.
    assert dijkstra(edges, 'A', 'C') == (0.3, ['A', 'B', 'C'])


def test_same_latency_and_hops_tie_goes_to_alphabetical_path():
    edges = [('A', 'C', 10), ('C', 'D', 10), ('A', 'B', 10), ('B', 'D', 10)]
    assert dijkstra(edges, 'A', 'D') == (20, ['A', 'B', 'D'])
    assert dijkstra(list(reversed(edges)), 'A', 'D') == (20, ['A', 'B', 'D'])


def test_lower_latency_still_beats_fewer_hops():
    edges = [('A', 'D', 23.5), ('A', 'B', 12.5), ('B', 'D', 10.9)]
    assert dijkstra(edges, 'A', 'D') == (23.4, ['A', 'B', 'D'])


def test_longer_path_with_more_hops_can_win():
    edges = [('A', 'E', 100), ('A', 'B', 1), ('B', 'C', 1), ('C', 'D', 1), ('D', 'E', 1)]
    assert dijkstra(edges, 'A', 'E') == (4, ['A', 'B', 'C', 'D', 'E'])
