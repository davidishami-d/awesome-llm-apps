"""
agents/decision_logic.py — Change-detection logic for the Price Monitoring Agent.

Determines whether a product's scraped data represents a meaningful change
compared to the previous snapshot. Used by DecisionTool in custom_tools.py.
"""


def is_significant_change(old_data, new_data):
    """
    Return True if the product data has meaningfully changed since the last check.

    A change is considered significant if either the price or availability
    differs from the previous snapshot. Missing or empty data is treated as
    significant (triggers an alert) to avoid silently dropping the first check.

    Args:
        old_data: Previous product data dict (may be empty on the first run).
        new_data: Freshly scraped product data dict.

    Returns:
        True if price or availability changed (or if either dict is empty).
        False if both fields are identical.
    """
    if not old_data or not new_data:
        return True

    try:
        old_price = old_data.get("current_price")
        new_price = new_data.get("current_price")

        old_availability = old_data.get("availability")
        new_availability = new_data.get("availability")

        return old_price != new_price or old_availability != new_availability

    except:
        return True
