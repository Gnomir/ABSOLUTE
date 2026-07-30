"""pytest configuration for aqoe SDK tests."""
import warnings
import pytest


@pytest.fixture(autouse=True)
def reset_default_client():
    """Reset the module-level default client before each test.

    Ensures test isolation — one test's configure() call doesn't
    bleed into the next test's _get_client() call.
    """
    import aqoe
    original = aqoe._default_client
    yield
    aqoe._default_client = original


def pytest_configure(config):
    warnings.filterwarnings(
        "ignore",
        message="No AQOE API key found",
        category=UserWarning,
    )
