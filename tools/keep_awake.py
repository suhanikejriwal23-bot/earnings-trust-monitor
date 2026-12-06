"""
keep_awake.py - open the deployed app like a visitor; click the wake button if it is asleep.
Run by .github/workflows/keep_awake.yml every 6 hours. Community Cloud sleeps apps after 12 hours
without traffic, and commits no longer wake them, so a real browser visit is used.
"""
import os
import re
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get("APP_URL")
if not URL:
    sys.exit("Set APP_URL (GitHub: Settings > Secrets and variables > Actions > APP_URL)")

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=120_000)
    page.wait_for_timeout(8_000)
    wake = page.get_by_role("button", name=re.compile("get this app back up", re.I))
    if wake.count():
        print("App was asleep: clicking wake button")
        wake.first.click()
        page.wait_for_timeout(90_000)          # give the container time to boot and load data
    else:
        print("App awake")
        page.wait_for_timeout(20_000)
    page.screenshot(path="keep_awake.png")
    b.close()
