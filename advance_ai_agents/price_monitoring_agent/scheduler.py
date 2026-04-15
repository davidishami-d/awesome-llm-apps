"""
scheduler.py — APScheduler background job for the Price Monitoring Agent.

Runs the three-agent CrewAI crew for every tracked product URL every 30
minutes.  Tracked URLs are read from `tracked_urls.json` (managed by the
Streamlit UI in app.py) and the latest scraped data is written back to
`product_data.json` after each run.

Run this module directly to start the background scheduler:
    python scheduler.py

The scheduler blocks the process until killed (uses BlockingScheduler).
"""

import json
from apscheduler.schedulers.blocking import BlockingScheduler
from agents.crewai_agents import run_agents
import os

TRACKED_URLS_FILE = "tracked_urls.json"
PRODUCT_DATA_FILE = "product_data.json"


def load_json(file_path, default_value):
    """Load a JSON file, returning `default_value` if the file is missing or corrupt."""
    if os.path.exists(file_path):
        try:
            with open(file_path, "r") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return default_value
    return default_value


def save_json(file_path, data):
    """Write `data` to `file_path` as pretty-printed JSON."""
    with open(file_path, "w") as f:
        json.dump(data, f, indent=2)


def check_prices():
    """
    Scheduled job: run the monitoring crew for every tracked product URL.

    Loads all tracked URLs from `tracked_urls.json`, retrieves the last known
    data for each from `product_data.json`, and calls `run_agents` to scrape,
    compare, and notify. Writes updated data back to `product_data.json`.
    Individual URL failures are silently swallowed to keep the scheduler alive.
    """
    tracked_data = load_json(TRACKED_URLS_FILE, {})
    previous_data_all = load_json(PRODUCT_DATA_FILE, {})
    updated_data_all = {}

    for url, old_data in tracked_data.items():
        try:
            prev_data = previous_data_all.get(url, {})
            new_data = run_agents(url, prev_data)
            updated_data_all[url] = new_data if new_data else prev_data
        except Exception:
            updated_data_all[url] = previous_data_all.get(url, {})

    save_json(PRODUCT_DATA_FILE, updated_data_all)

scheduler = BlockingScheduler()
scheduler.add_job(check_prices, 'interval', minutes=30)


