import pytest
from playwright.sync_api import Page, expect

from config.settings import settings
from data.constants import SEARCH_MATCHES, SEARCH_QUERY, TARIFFS_PATH
from pages.login_page import LoginPage
from pages.tariffs_page import TariffsPage


@pytest.mark.smoke
def test_login_with_valid_credentials_opens_tariff_list(page: Page) -> None:
    """
    An admin signs in and sees the tariff list.

    Steps:
      1. Open the login page and sign in as the admin
      2. The tariff list opens with the admin's email in the header
    """
    # Step 1
    LoginPage(page).open().login(settings.admin_email, settings.admin_password)

    # Step 2
    expect(page).to_have_url(f"{settings.base_url}{TARIFFS_PATH}")
    tariffs = TariffsPage(page)
    tariffs.wait_loaded()
    expect.soft(tariffs.header.user_email).to_have_text(settings.admin_email)
    expect.soft(tariffs.rows.first).to_be_visible()


@pytest.mark.smoke
def test_tariff_search_with_name_shows_only_matching_rows(page: Page) -> None:
    """
    Search by name narrows the list.

    Steps:
      1. Sign in
      2. Search by a part of the name
      3. Only the matching tariffs are listed
    """
    # Step 1
    LoginPage(page).open().login(settings.admin_email, settings.admin_password)
    tariffs = TariffsPage(page)
    tariffs.wait_loaded()

    # Step 2
    tariffs.search(SEARCH_QUERY)

    # Step 3
    expect(tariffs.rows).to_have_count(SEARCH_MATCHES)
    for i in range(SEARCH_MATCHES):
        expect(tariffs.rows.nth(i)).to_contain_text(SEARCH_QUERY)
