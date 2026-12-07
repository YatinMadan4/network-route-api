import pytest
from rest_framework.test import APIClient


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def add_node(client):
    def _add(name):
        response = client.post('/nodes', {'name': name}, format='json')
        assert response.status_code == 201, response.data
        return response.data
    return _add


@pytest.fixture
def add_edge(client):
    def _add(source, destination, latency):
        response = client.post(
            '/edges',
            {'source': source, 'destination': destination, 'latency': latency},
            format='json',
        )
        assert response.status_code == 201, response.data
        return response.data
    return _add


@pytest.fixture
def sample_network(add_node, add_edge):
    """A -> B -> D is cheaper (23.4) than the direct A -> D (30)."""
    for name in ['ServerA', 'ServerB', 'ServerC', 'ServerD']:
        add_node(name)
    add_edge('ServerA', 'ServerB', 12.5)
    add_edge('ServerB', 'ServerD', 10.9)
    add_edge('ServerA', 'ServerD', 30)
    add_edge('ServerB', 'ServerC', 10.1)
