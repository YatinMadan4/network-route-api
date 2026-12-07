import pytest

pytestmark = pytest.mark.django_db


def test_root_redirects_to_docs(client):
    response = client.get('/')
    assert response.status_code == 302
    assert response['Location'] == '/docs'


def test_swagger_ui_page(client):
    response = client.get('/docs')
    assert response.status_code == 200
    assert b'swagger' in response.content.lower()


def test_schema_lists_every_endpoint(client):
    response = client.get('/schema', HTTP_ACCEPT='application/json')
    assert response.status_code == 200
    paths = response.json()['paths']
    assert set(paths) == {
        '/nodes', '/nodes/{id}', '/edges', '/edges/{id}', '/routes/shortest', '/routes/history',
    }
    assert set(paths['/nodes']) == {'get', 'post'}
    assert set(paths['/nodes/{id}']) == {'delete'}
