#!/bin/zsh

echo "Running Cable Management System Tests..."

# Install test dependencies if needed
python -m pip install pytest-asyncio pytest-django pytest-playwright

# Install browsers for Playwright
python -m playwright install chromium

# Run the tests with settings for async support
DJANGO_ALLOW_ASYNC_UNSAFE=true PYTHONPATH=. python -m pytest tests/ -v --headed --asyncio-mode=strict
