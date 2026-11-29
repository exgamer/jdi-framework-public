import pytest
from playwright.sync_api import Page, expect

from config.settings import settings
from data.constants import NEW_TARIFF_NAME, NEW_TARIFF_PRICE
from pages.login_page import LoginPage
from pages.tariffs_page import TariffsPage


@pytest.mark.regression
def test_tariff_delete_confirmed_removes_row(page: Page) -> None:
    """
    A confirmed delete removes the tariff. The test creates its own tariff and deletes it — the data stays as it was.

    Steps:
      1. Sign in
      2. Create a tariff
      3. Delete it and confirm
      4. The list is rendered and has no such row
    """
    # Step 1
    LoginPage(page).open().login(settings.admin_email, settings.admin_password)
    tariffs = TariffsPage(page)
    tariffs.wait_loaded()

    # Step 2
    tariffs.add(NEW_TARIFF_NAME, NEW_TARIFF_PRICE)

    # Step 3
    tariffs.delete(NEW_TARIFF_NAME)

    # Step 4 — absence anchored: the list has its data first
    expect(tariffs.rows.first).to_be_visible()
    expect(tariffs.row(NEW_TARIFF_NAME)).to_have_count(0)


@pytest.mark.regression
def test_tariff_delete_cancelled_keeps_row(page: Page) -> None:
    """
    Cancel in the confirmation keeps the tariff.

    Steps:
      1. Sign in and create a tariff
      2. Start the delete and cancel
      3. The tariff is still listed
      4. Clean up: delete it
    """
    # Step 1
    LoginPage(page).open().login(settings.admin_email, settings.admin_password)
    tariffs = TariffsPage(page)
    tariffs.wait_loaded()
    tariffs.add(NEW_TARIFF_NAME, NEW_TARIFF_PRICE)

    # Step 2
    tariffs.start_delete(NEW_TARIFF_NAME)
    tariffs.confirm_modal.cancel()

    # Step 3
    expect(tariffs.row(NEW_TARIFF_NAME)).to_be_visible()

    # Step 4
    tariffs.delete(NEW_TARIFF_NAME)
    expect(tariffs.rows.first).to_be_visible()
    expect(tariffs.row(NEW_TARIFF_NAME)).to_have_count(0)
