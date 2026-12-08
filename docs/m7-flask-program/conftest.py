import pytest

from app import create_app
from tests.helpers import Browser


@pytest.fixture
def app():
    return create_app({"TESTING": True, "SECRET_KEY": "test-key"})


@pytest.fixture
def b(app):
    return Browser(app.test_client())
