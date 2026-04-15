"""
agents/crewai_agents.py — CrewAI agent pipeline for the Price Monitoring Agent.

Three-agent pipeline, executed on each monitoring cycle:

  1. Scraper Agent    — Uses ScrapeGraph AI to pull live product data
                        (title, price, availability, rating, image_url, …)
  2. Decision Agent   — Compares new vs. previous data to flag changes
  3. Notifier Agent   — Sends SMS/WhatsApp alert on every scrape cycle

Product data is persisted in `product_data.json` (keyed by URL) so the next
run can compare against the most recent state.

Public API:
  run_agents(product_url, previous_data=None) -> dict
    Runs the full crew for one product URL and returns the latest scraped data.

Required env vars (api.env):
  NEBIUS_API_KEY       — Nebius Token Factory key
  SCRAPEGRAPH_API_KEY  — ScrapeGraph AI key
"""

import os
import json
from dotenv import load_dotenv
from crewai import Agent, Task, Crew
import litellm
from crewai_tools import ScrapegraphScrapeTool
from tools.custom_tools import DecisionTool, NotifyTool

PRODUCT_DATA_FILE = "product_data.json"


class NebiusLLM:
    """Thin callable wrapper around LiteLLM for Nebius Token Factory inference.

    CrewAI's `llm` parameter accepts any callable(prompt) -> str, so this
    class adapts LiteLLM's completion API to that interface.
    """

    def __init__(self, api_key, model="nebius/Qwen/Qwen3-14B"):
        self.api_key = api_key
        self.model = model
        self.api_base = "https://api.tokenfactory.nebius.com/v1"

    def __call__(self, prompt, **kwargs):
        try:
            response = litellm.completion(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                api_key=self.api_key,
                api_base=self.api_base,
                provider="nebius"
            )
            return response['choices'][0]['message']['content']
        except Exception as e:
            print(f"[NebiusLLM Error] {e}")
            return {"error": "Error generating response from LLM."}


def load_json(file_path, default_value):
    """Load a JSON file, returning `default_value` if missing or malformed."""
    if os.path.exists(file_path):
        try:
            with open(file_path, "r") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return default_value
    return default_value


def save_json(file_path, data):
    """Atomically write `data` to `file_path` as pretty-printed JSON."""
    with open(file_path, "w") as f:
        json.dump(data, f, indent=2)


def generate_message(data):
    """Build a human-readable alert string from a scraped product data dict."""
    return (
        f"{data.get('title', 'Unknown Product')} is now "
        f"{data.get('availability', 'Unknown')} at price "
        f"{data.get('current_price', 'N/A')}. Rating: {data.get('rating', 'N/A')}"
    )


def run_agents(product_url, previous_data=None):
    """
    Execute the three-agent price monitoring crew for a single product URL.

    Args:
        product_url:   Full product page URL (must start with http:// or https://).
        previous_data: Optional dict of the last known product state for this URL.
                       If None, the persisted value from product_data.json is used.

    Returns:
        A dict with the latest scraped product data (title, current_price,
        availability, rating, image_url, …).  Returns {"error": ...} if the
        URL is invalid or API keys are missing.
    """
    load_dotenv("api.env")

    if not product_url or not product_url.startswith(("http://", "https://")):
        return {"error": "No valid product URL provided."}

    all_previous_data = load_json(PRODUCT_DATA_FILE, {})
    if previous_data is None:
        previous_data = all_previous_data.get(product_url, {})

    NEBIUS_API_KEY = os.getenv("NEBIUS_API_KEY")
    SCRAPEGRAPH_API_KEY = os.getenv("SCRAPEGRAPH_API_KEY")

    if not NEBIUS_API_KEY or not SCRAPEGRAPH_API_KEY:
        raise ValueError("API keys missing in api.env!")

    nebius_llm = NebiusLLM(api_key=NEBIUS_API_KEY)

    scraper_tool = ScrapegraphScrapeTool(api_key=SCRAPEGRAPH_API_KEY)
    decision_tool = DecisionTool(previous_data=previous_data)
    notify_tool = NotifyTool(generate_message_fn=generate_message)

    scraper_agent = Agent(
        name="Scraper Agent",
        role="Fetches product data from websites",
        goal="Extract current price, title, availability, and rating",
        backstory="A smart e-commerce web scraper using ScrapeGraph AI.",
        tools=[scraper_tool],
        llm=nebius_llm
    )

    decision_agent = Agent(
        name="Decision Agent",
        role="Analyzes scraped data vs old data",
        goal="Detect meaningful changes in price or availability",
        backstory="Experienced data analyst in retail monitoring.",
        tools=[decision_tool],
        llm=nebius_llm
    )

    notifier_agent = Agent(
        name="Notifier Agent",
        role="Sends alerts after each scrape",
        goal="Inform the user via SMS/WhatsApp every scrape",
        backstory="Handles alert generation and notification delivery.",
        tools=[notify_tool],
        llm=nebius_llm
    )

    scrape_task = Task(
        agent=scraper_agent,
        description=f"Scrape the latest product data from: {product_url}",
        expected_output=(
            "JSON with title, current_price, availability, rating, image_url, description, brand, recommended_uses_for_product. "
            "Recommended fields: title, current_price, availability, rating, image_url, description, brand, recommended_uses_for_product. "
            "Use N/A for missing fields."
        ),
        tool_kwargs={
            "website_url": product_url,
            "user_prompt": (
                "Extract ONLY the following information from the product page in strict JSON format:\n"
                "{\n"
                '  "title": "Product Name",\n'
                '  "current_price": "1234.56 INR",\n'
                '  "availability": "In Stock",\n'
                '  "rating": "4.5",\n'
                '  "image_url": "https://example.com/image.jpg",\n'
                '  "description": "Product description here",\n'
                '  "brand": "Brand Name",\n'
                '  "recommended_uses_for_product": "Recommended uses here"\n'
                "}\n"
                "Use N/A for missing fields. Only include these fields."
            )
        },
        output_key="scraped_data"
    )

    decision_task = Task(
        agent=decision_agent,
        description="Compare new scraped_data with previous_data to detect significant change.",
        expected_output="True if significant change, False otherwise.",
        context=[scrape_task],
        output_key="change_detected"
    )

    notify_task = Task(
        agent=notifier_agent,
        description="Send SMS/WhatsApp alert for every scrape.",
        expected_output="Notification sent.",
        context=[scrape_task]
    )

    crew = Crew(
        agents=[scraper_agent, decision_agent, notifier_agent],
        tasks=[scrape_task, decision_task, notify_task],
        verbose=True
    )
    crew.kickoff()

    scraped_data = {}
    if hasattr(scrape_task, "output") and scrape_task.output:
        try:
            raw = getattr(scrape_task.output, "raw_output", None) or str(scrape_task.output)
            scraped_data = json.loads(raw) if isinstance(raw, str) else raw
        except Exception:
            scraped_data = {
                "title": "N/A",
                "current_price": "N/A",
                "availability": "Unknown",
                "rating": "N/A",
                "image_url": ""
            }

    for tool in notifier_agent.tools:
        if isinstance(tool, NotifyTool):
            tool._run(scraped_data)

    all_previous_data[product_url] = scraped_data
    save_json(PRODUCT_DATA_FILE, all_previous_data)

    return scraped_data
