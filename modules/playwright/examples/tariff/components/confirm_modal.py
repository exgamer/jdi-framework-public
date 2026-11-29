from playwright.sync_api import Locator, Page


class ConfirmModal:
    """The confirmation dialog of a destructive action."""

    def __init__(self, page: Page) -> None:
        self.page = page
        self.container: Locator = page.get_by_role("dialog", name="Удалить тариф?")
        self.confirm_button: Locator = self.container.get_by_role("button", name="Удалить")
        self.cancel_button: Locator = self.container.get_by_role("button", name="Отмена")

    def confirm(self) -> None:
        self.confirm_button.click()
        self.container.wait_for(state="hidden")

    def cancel(self) -> None:
        self.cancel_button.click()
        self.container.wait_for(state="hidden")
