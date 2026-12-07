import pytest

pytestmark = pytest.mark.django_db


# ---------- POST /nodes ----------

def test_add_node(client):
    response = client.post('/nodes', {'name': 'ServerA'}, format='json')
    assert response.status_code == 201
    assert response.json() == {'id': response.json()['id'], 'name': 'ServerA'}


@pytest.mark.parametrize('body', [{}, {'name': ''}, {'name': '   '}, {'name': None}])
def test_add_node_name_missing(client, body):
    response = client.post('/nodes', body, format='json')
    assert response.status_code == 400
    assert 'name' in response.json()


def test_add_node_duplicate(client, add_node):
    add_node('ServerA')
    response = client.post('/nodes', {'name': 'ServerA'}, format='json')
    assert response.status_code == 400
    assert 'name' in response.json()


def test_add_node_duplicate_after_trimming_spaces(client, add_node):
    add_node('ServerA')
    response = client.post('/nodes', {'name': '  ServerA  '}, format='json')
    assert response.status_code == 400


# ---------- POST /edges ----------

def test_add_edge(client, add_node):
    add_node('ServerA')
    add_node('ServerB')
    response = client.post(
        '/edges', {'source': 'ServerA', 'destination': 'ServerB', 'latency': 12.5}, format='json'
    )
    assert response.status_code == 201
    body = response.json()
    assert body['source'] == 'ServerA'
    assert body['destination'] == 'ServerB'
    assert body['latency'] == 12.5
    assert isinstance(body['id'], int)


@pytest.mark.parametrize('missing', ['source', 'destination', 'latency'])
def test_add_edge_missing_field(client, add_node, missing):
    add_node('ServerA')
    add_node('ServerB')
    body = {'source': 'ServerA', 'destination': 'ServerB', 'latency': 5}
    del body[missing]
    response = client.post('/edges', body, format='json')
    assert response.status_code == 400
    assert missing in response.json()


@pytest.mark.parametrize('latency', [0, -1, -0.5, 'abc', 'NaN', 'Infinity'])
def test_add_edge_bad_latency(client, add_node, latency):
    add_node('ServerA')
    add_node('ServerB')
    response = client.post(
        '/edges', {'source': 'ServerA', 'destination': 'ServerB', 'latency': latency}, format='json'
    )
    assert response.status_code == 400
    assert 'latency' in response.json()


def test_add_edge_duplicate(client, add_node, add_edge):
    add_node('ServerA')
    add_node('ServerB')
    add_edge('ServerA', 'ServerB', 12.5)
    response = client.post(
        '/edges', {'source': 'ServerA', 'destination': 'ServerB', 'latency': 99}, format='json'
    )
    assert response.status_code == 400


def test_reverse_edge_is_not_a_duplicate(client, add_node, add_edge):
    add_node('ServerA')
    add_node('ServerB')
    add_edge('ServerA', 'ServerB', 12.5)
    add_edge('ServerB', 'ServerA', 12.5)


@pytest.mark.parametrize('field', ['source', 'destination'])
def test_add_edge_node_not_found(client, add_node, field):
    add_node('ServerA')
    add_node('ServerB')
    body = {'source': 'ServerA', 'destination': 'ServerB', 'latency': 5, field: 'Ghost'}
    response = client.post('/edges', body, format='json')
    assert response.status_code == 400
    assert field in response.json()


def test_add_edge_trims_node_names(client, add_node):
    add_node('ServerA')
    add_node('ServerB')
    response = client.post(
        '/edges', {'source': '  ServerA ', 'destination': 'ServerB\t', 'latency': 5}, format='json'
    )
    assert response.status_code == 201
    assert response.json()['source'] == 'ServerA'
    assert response.json()['destination'] == 'ServerB'


def test_add_edge_names_are_case_sensitive(client, add_node):
    add_node('ServerA')
    add_node('ServerB')
    response = client.post(
        '/edges', {'source': 'servera', 'destination': 'ServerB', 'latency': 5}, format='json'
    )
    assert response.status_code == 400
    assert 'source' in response.json()


def test_add_edge_blank_node_name(client, add_node):
    add_node('ServerB')
    response = client.post(
        '/edges', {'source': '   ', 'destination': 'ServerB', 'latency': 5}, format='json'
    )
    assert response.status_code == 400
    assert 'source' in response.json()


def test_add_edge_self_loop_rejected(client, add_node):
    add_node('ServerA')
    response = client.post(
        '/edges', {'source': 'ServerA', 'destination': 'ServerA', 'latency': 5}, format='json'
    )
    assert response.status_code == 400
