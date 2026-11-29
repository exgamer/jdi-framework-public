from playwright.sync_api import Locator, Page, TimeoutError as PlaywrightTimeoutError

from data.constants import OPTIONAL_MODAL_TIMEOUT_MS


class CookieBanner:
    """Optional: shown once per browser, may cover the page — dismissed if it appears."""

    def __init__(self, page: Page) -> None:
        self.page = page
        self.container: Locator = page.get_by_role("dialog", name="Cookies")
        self.accept_button: Locator = self.container.get_by_role("button", name="Понятно")

    def accept_if_visible(self, timeout: int = OPTIONAL_MODAL_TIMEOUT_MS) -> None:
        try:
            self.container.wait_for(state="visible", timeout=timeout)
        except PlaywrightTimeoutError:
            return  # did not appear — expected

        self.accept_button.click()
        self.container.wait_for(state="hidden")
