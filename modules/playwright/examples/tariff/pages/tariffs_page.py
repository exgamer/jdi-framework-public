from playwright.sync_api import Locator, Page

from components.confirm_modal import ConfirmModal
from components.cookie_banner import CookieBanner
from components.header import Header
from data.constants import TARIFFS_PATH
from framework.base_page import BasePage


class TariffsPage(BasePage):
    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.header = Header(page)
        self.cookies = CookieBanner(page)
        self.confirm_modal = ConfirmModal(page)
        self.list: Locator = page.get_by_test_id("tariff-list")
        self.rows: Locator = page.get_by_test_id("tariff-row")
        self.search_input: Locator = page.get_by_label("Поиск по названию")
        self.add_button: Locator = page.get_by_role("button", name="Добавить тариф")
        self.name_input: Locator = page.get_by_label("Название")
        self.price_input: Locator = page.get_by_label("Цена в час")
        self.save_button: Locator = page.get_by_role("button", name="Сохранить")

    def open(self) -> "TariffsPage":
        self.page.goto(TARIFFS_PATH, wait_until="domcontentloaded")
        self.wait_loaded()
        return self

    def wait_loaded(self) -> None:
        """The list is rendered with its data (the anchor of absence checks); the optional banner is dismissed."""
        self.rows.first.wait_for(state="visible")
        self.cookies.accept_if_visible()

    def row(self, name: str) -> Locator:
        return self.rows.filter(has_text=name)

    def search(self, query: str) -> None:
        self.search_input.fill(query)

    def add(self, name: str, price: str) -> None:
        self.add_button.click()
        self.name_input.wait_for(state="visible")
        self.name_input.fill(name)
        self.price_input.fill(price)
        self.save_button.click()
        self.row(name).wait_for(state="visible")

    def start_delete(self, name: str) -> None:
        self.row(name).get_by_role("button", name=f"Удалить {name}").click()
        self.confirm_modal.container.wait_for(state="visible")

    def delete(self, name: str) -> None:
        self.start_delete(name)
        self.confirm_modal.confirm()
