from playwright.sync_api import Locator, Page

from data.constants import LOGIN_PATH
from framework.base_page import BasePage


class LoginPage(BasePage):
    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.email_input: Locator = page.get_by_label("Email")
        self.password_input: Locator = page.get_by_label("Пароль")
        self.submit_button: Locator = page.get_by_role("button", name="Войти")
        self.error: Locator = page.get_by_role("alert")

    def open(self) -> "LoginPage":
        self.page.goto(LOGIN_PATH, wait_until="domcontentloaded")
        self.submit_button.wait_for(state="visible")
        return self

    def login(self, email: str, password: str) -> None:
        self.email_input.fill(email)
        self.password_input.fill(password)
        self.submit_button.click()
