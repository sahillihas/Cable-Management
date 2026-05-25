import pytest
import asyncio
from django.contrib.auth.models import User
from django.test import Client
from asgiref.sync import sync_to_async
from django.db import transaction
from playwright.sync_api import sync_playwright

# Configure asyncio event loop policy for Windows compatibility
try:
    from asyncio import WindowsSelectorEventLoopPolicy
    asyncio.set_event_loop_policy(WindowsSelectorEventLoopPolicy())
except ImportError:
    pass

@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for each test case."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="session")
def django_db_setup():
    # Use test database settings
    pass

from .utils import create_test_user, async_fixture

@pytest.fixture(scope='function')
async def admin_user():
    return await create_test_user(username='admin', password='adminpass', is_superuser=True)

@pytest.fixture
def client():
    return Client()

@pytest.fixture(scope="session")
def browser_context_args():
    return {
        "viewport": {
            "width": 1920,
            "height": 1080,
        },
        "ignore_https_errors": True,
    }

@pytest.fixture(scope='session')
def browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False)
        try:
            yield browser
        finally:
            browser.close()

@pytest.fixture
def page(browser, browser_context_args):
    context = browser.new_context(**browser_context_args)
    page = context.new_page()
    try:
        yield page
    finally:
        page.close()
        context.close()
