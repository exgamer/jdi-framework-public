from playwright.sync_api import Page


class BasePage:
    """Base of every page object: holds the page; navigation and actions — in the pages."""

    def __init__(self, page: Page) -> None:
        self.page = page
