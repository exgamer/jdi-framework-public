import pytest
from playwright.sync_api import Page, expect

from config.settings import settings
from data.constants import LOGIN_PATH, WRONG_PASSWORD
from pages.login_page import LoginPage
from pages.tariffs_page import TariffsPage


@pytest.mark.regression
def test_login_with_wrong_password_shows_error_and_stays(page: Page) -> None:
    """
    A wrong password does not sign in.

    Steps:
      1. Open the login page and sign in with a wrong password
      2. The error is shown, the page stays the login page
    """
    # Step 1
    login = LoginPage(page).open()
    login.login(settings.admin_email, WRONG_PASSWORD)

    # Step 2
    expect(login.error).to_be_visible()
    expect(page).to_have_url(f"{settings.base_url}{LOGIN_PATH}")


@pytest.mark.regression
def test_logout_from_tariffs_returns_to_login(page: Page) -> None:
    """
    Logout ends the session.

    Steps:
      1. Sign in
      2. Log out from the header
      3. The login page opens
    """
    # Step 1
    LoginPage(page).open().login(settings.admin_email, settings.admin_password)
    tariffs = TariffsPage(page)
    tariffs.wait_loaded()

    # Step 2
    tariffs.header.logout()

    # Step 3
    expect(page).to_have_url(f"{settings.base_url}{LOGIN_PATH}")
