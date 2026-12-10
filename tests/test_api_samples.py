"""GET /samples"""

from helpers import ALL_FILES


def test_lists_every_sample_file(client):
    response = client.get("/samples")
    assert response.status_code == 200
    assert response.json() == ALL_FILES
