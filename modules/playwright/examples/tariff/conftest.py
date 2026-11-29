import pytest
from playwright.sync_api import Page

from config.settings import settings


@pytest.fixture(scope="session")
def base_url() -> str:
    """pytest-playwright resolves `page.goto("/path")` against it."""
    if not settings.base_url:
        pytest.exit("BASE_URL is not set: copy .env.example to .env", returncode=2)
    return settings.base_url


@pytest.fixture(autouse=True)
def configure_page(page: Page) -> Page:
    page.set_default_timeout(settings.default_timeout_ms)
    page.set_default_navigation_timeout(settings.default_timeout_ms)
    return page
