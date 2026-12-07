from datetime import datetime, timedelta
from datetime import timezone as dt_timezone

import pytest
from django.utils import timezone

from network.models import RouteQuery

pytestmark = pytest.mark.django_db


def shortest(client, source, destination):
    return client.post(
        '/routes/shortest', {'source': source, 'destination': destination}, format='json'
    )


# ---------- POST /routes/shortest ----------

def test_shortest_route(client, sample_network):
    response = shortest(client, 'ServerA', 'ServerD')
    assert response.status_code == 200
    assert response.json() == {'total_latency': 23.4, 'path': ['ServerA', 'ServerB', 'ServerD']}


def test_no_path_returns_404(client, sample_network):
    response = shortest(client, 'ServerD', 'ServerA')  # edges are one-way
    assert response.status_code == 404
    assert response.json() == {'error': 'No path exists between ServerD and ServerA'}


@pytest.mark.parametrize('body', [
    {'source': 'Ghost', 'destination': 'ServerD'},
    {'source': 'ServerA', 'destination': 'Ghost'},
    {'source': 'ServerA'},
    {'destination': 'ServerD'},
    {},
])
def test_invalid_or_missing_nodes(client, sample_network, body):
    response = client.post('/routes/shortest', body, format='json')
    assert response.status_code == 400


def test_shortest_route_trims_node_names(client, sample_network):
    response = shortest(client, ' ServerA ', 'ServerD  ')
    assert response.status_code == 200
    assert response.json()['path'] == ['ServerA', 'ServerB', 'ServerD']
    assert client.get('/routes/history').json()[0]['source'] == 'ServerA'


def test_shortest_route_tie_prefers_fewer_hops(client, add_node, add_edge):
    for name in ['ServerA', 'ServerB', 'ServerD']:
        add_node(name)
    add_edge('ServerA', 'ServerB', 12.5)
    add_edge('ServerB', 'ServerD', 10.9)
    add_edge('ServerA', 'ServerD', 23.4)
    response = shortest(client, 'ServerA', 'ServerD')
    assert response.json() == {'total_latency': 23.4, 'path': ['ServerA', 'ServerD']}


def test_same_source_and_destination(client, sample_network):
    response = shortest(client, 'ServerA', 'ServerA')
    assert response.status_code == 200
    assert response.json() == {'total_latency': 0.0, 'path': ['ServerA']}


# ---------- GET /routes/history ----------

def test_history_records_successful_lookups(client, sample_network):
    shortest(client, 'ServerA', 'ServerD')
    shortest(client, 'ServerB', 'ServerC')

    response = client.get('/routes/history')
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 2

    newest, oldest = rows
    assert newest['source'] == 'ServerB'
    assert newest['destination'] == 'ServerC'
    assert newest['total_latency'] == 10.1
    assert newest['path'] == ['ServerB', 'ServerC']
    assert oldest['path'] == ['ServerA', 'ServerB', 'ServerD']
    assert set(newest) == {'id', 'source', 'destination', 'total_latency', 'path', 'created_at'}
    assert newest['created_at'].endswith('Z')


def test_history_skips_failed_lookups(client, sample_network):
    shortest(client, 'ServerD', 'ServerA')  # 404
    shortest(client, 'Ghost', 'ServerA')    # 400
    assert client.get('/routes/history').json() == []


def test_history_filters_by_source_and_destination(client, sample_network):
    shortest(client, 'ServerA', 'ServerD')
    shortest(client, 'ServerA', 'ServerC')
    shortest(client, 'ServerB', 'ServerC')

    by_source = client.get('/routes/history', {'source': 'ServerA'}).json()
    assert {row['destination'] for row in by_source} == {'ServerD', 'ServerC'}

    by_both = client.get('/routes/history', {'source': 'ServerA', 'destination': 'ServerC'}).json()
    assert len(by_both) == 1
    assert by_both[0]['path'] == ['ServerA', 'ServerB', 'ServerC']


def test_history_limit(client, sample_network):
    for _ in range(5):
        shortest(client, 'ServerA', 'ServerD')
    assert len(client.get('/routes/history', {'limit': 3}).json()) == 3


@pytest.mark.parametrize('limit', ['0', '-1', 'abc'])
def test_history_bad_limit(client, limit):
    assert client.get('/routes/history', {'limit': limit}).status_code == 400


def test_history_date_range(client, sample_network):
    shortest(client, 'ServerA', 'ServerD')
    shortest(client, 'ServerB', 'ServerC')
    # Backdate the first lookup by two days.
    old = RouteQuery.objects.get(destination='ServerD')
    RouteQuery.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=2))

    yesterday = (timezone.now() - timedelta(days=1)).strftime('%Y-%m-%dT%H:%M:%SZ')

    recent = client.get('/routes/history', {'date_from': yesterday}).json()
    assert [row['destination'] for row in recent] == ['ServerC']

    older = client.get('/routes/history', {'date_to': yesterday}).json()
    assert [row['destination'] for row in older] == ['ServerD']


@pytest.fixture
def lookups_around_midnight(client, sample_network):
    """One lookup late on Feb 20 (UTC), one early on Feb 21 (UTC)."""
    shortest(client, 'ServerA', 'ServerD')
    shortest(client, 'ServerB', 'ServerC')
    RouteQuery.objects.filter(destination='ServerD').update(
        created_at=datetime(2026, 2, 20, 23, 30, tzinfo=dt_timezone.utc)
    )
    RouteQuery.objects.filter(destination='ServerC').update(
        created_at=datetime(2026, 2, 21, 0, 30, tzinfo=dt_timezone.utc)
    )


@pytest.mark.parametrize('params, expected', [
    ({'date_to': '2026-02-20'}, ['ServerD']),                            # includes all of Feb 20
    ({'date_from': '2026-02-21'}, ['ServerC']),                          # starts at 00:00 Feb 21
    ({'date_from': '2026-02-20', 'date_to': '2026-02-20'}, ['ServerD']), # one whole day
    ({'date_from': '2026-02-20'}, ['ServerC', 'ServerD']),
    ({'date_to': '2026-02-20T23:00:00Z'}, []),                           # timestamps stay exact
])
def test_history_date_only_filters_cover_whole_utc_days(client, lookups_around_midnight, params, expected):
    rows = client.get('/routes/history', params).json()
    assert [row['destination'] for row in rows] == expected


@pytest.mark.parametrize('params', [
    {'date_from': 'not-a-date'},
    {'date_from': '2026-02-30'},
    {'date_from': '2026-02-21', 'date_to': '2026-02-20'},
    {'date_from': '2026-02-21T00:00:00Z', 'date_to': '2026-02-20T00:00:00Z'},
])
def test_history_bad_dates(client, params):
    assert client.get('/routes/history', params).status_code == 400
