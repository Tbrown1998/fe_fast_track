# extract.py
import logging

import requests

BASE_URL = "https://fakestoreapi.com"
TIMEOUT = 30


def _get(endpoint):
    response = requests.get(f"{BASE_URL}/{endpoint}", timeout=TIMEOUT)
    response.raise_for_status()
    data = response.json()
    logging.info("=== Fetched /%s (%d records) ===", endpoint, len(data))
    return data


def fetch_api_data():
    """Fetch product, user, cart, and category data from fakestoreapi."""
    logging.info("=== Fetching data from fakestoreapi... ===")
    try:
        products = _get("products")
        users = _get("users")
        carts = _get("carts")
        categories = _get("products/categories")
    except requests.RequestException as e:
        logging.error("=== API request failed: %s ===", e)
        raise

    logging.info("=== API requests completed successfully. ===")
    return products, users, carts, categories
