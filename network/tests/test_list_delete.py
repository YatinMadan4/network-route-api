import pytest

from network.models import Edge, Node

pytestmark = pytest.mark.django_db


def shortest(client, source, destination):
    return client.post(
        '/routes/shortest', {'source': source, 'destination': destination}, format='json'
    )


# ---------- GET /nodes, GET /edges ----------

def test_list_nodes_empty(client):
    response = client.get('/nodes')
    assert response.status_code == 200
    assert response.json() == []


def test_list_nodes(client, add_node):
    a = add_node('ServerA')
    b = add_node('ServerB')
    assert client.get('/nodes').json() == [a, b]


def test_list_edges(client, sample_network):
    response = client.get('/edges')
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 4
    assert rows[0] == {'id': rows[0]['id'], 'source': 'ServerA', 'destination': 'ServerB', 'latency': 12.5}
    assert [row['id'] for row in rows] == sorted(row['id'] for row in rows)


# ---------- DELETE /edges/{id} ----------

def test_delete_edge(client, add_node, add_edge):
    add_node('ServerA')
    add_node('ServerB')
    edge = add_edge('ServerA', 'ServerB', 5)

    response = client.delete(f"/edges/{edge['id']}")
    assert response.status_code == 204
    assert client.get('/edges').json() == []
    assert len(client.get('/nodes').json()) == 2  # nodes stay


def test_delete_edge_not_found(client):
    response = client.delete('/edges/999')
    assert response.status_code == 404
    assert response.json() == {'error': 'Edge 999 not found'}


def test_deleted_edge_changes_shortest_route(client, sample_network):
    ab = Edge.objects.get(source__name='ServerA', destination__name='ServerB')
    client.delete(f'/edges/{ab.id}')
    response = shortest(client, 'ServerA', 'ServerD')
    assert response.json() == {'total_latency': 30.0, 'path': ['ServerA', 'ServerD']}


def test_edge_can_be_added_again_after_delete(client, add_node, add_edge):
    add_node('ServerA')
    add_node('ServerB')
    edge = add_edge('ServerA', 'ServerB', 5)
    client.delete(f"/edges/{edge['id']}")
    add_edge('ServerA', 'ServerB', 7)


# ---------- DELETE /nodes/{id} ----------

def test_delete_node_removes_its_edges(client, sample_network):
    server_b = Node.objects.get(name='ServerB')
    response = client.delete(f'/nodes/{server_b.id}')
    assert response.status_code == 204

    assert 'ServerB' not in [n['name'] for n in client.get('/nodes').json()]
    edges = client.get('/edges').json()
    assert edges == [{'id': edges[0]['id'], 'source': 'ServerA', 'destination': 'ServerD', 'latency': 30.0}]


def test_delete_node_not_found(client):
    response = client.delete('/nodes/999')
    assert response.status_code == 404
    assert response.json() == {'error': 'Node 999 not found'}


def test_history_survives_node_delete(client, sample_network):
    shortest(client, 'ServerA', 'ServerD')
    client.delete(f"/nodes/{Node.objects.get(name='ServerB').id}")

    rows = client.get('/routes/history').json()
    assert rows[0]['path'] == ['ServerA', 'ServerB', 'ServerD']


def test_deleted_node_name_can_be_reused(client, add_node):
    node = add_node('ServerA')
    client.delete(f"/nodes/{node['id']}")
    add_node('ServerA')


@pytest.mark.parametrize('method, path', [
    ('delete', '/nodes'),
    ('delete', '/edges'),
    ('get', '/nodes/1'),
    ('post', '/edges/1'),
])
def test_unsupported_methods(client, method, path):
    assert getattr(client, method)(path).status_code == 405


def test_non_numeric_id_is_404(client):
    assert client.delete('/nodes/abc').status_code == 404
