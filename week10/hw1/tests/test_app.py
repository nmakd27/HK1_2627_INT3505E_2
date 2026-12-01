import pytest
from app import app

@pytest.fixture
def client():
    return app.test_client()

def test_index_route(client):
    response = client.get("/api/books")
    assert response.status_code == 200
    assert isinstance(response.get_json(), list)
    assert len(response.get_json()) == 3

def test_get_one_book(client):
    response = client.get("/api/books/1")
    assert response.status_code == 200
    assert response.get_json()["title"] == "Clean Code"

def test_get_book_not_found(client):
    response = client.get("/api/books/9999")
    assert response.status_code == 404
    assert response.get_json()["error"] == "Book not found"

def test_not_found_route(client):
    response = client.get("/invalid-path-12345")
    assert response.status_code == 404