from playwright.sync_api import Locator, Page


class Header:
    """The signed-in user's header — on every page after login."""

    def __init__(self, page: Page) -> None:
        self.page = page
        self.user_email: Locator = page.get_by_test_id("user-email")
        self.logout_button: Locator = page.get_by_role("button", name="Выйти")

    def logout(self) -> None:
        self.logout_button.click()
        self.page.wait_for_load_state("domcontentloaded")
