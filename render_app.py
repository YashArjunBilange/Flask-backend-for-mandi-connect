from flask import Flask, request, jsonify
from cachetools import TTLCache, cached
from dotenv import load_dotenv
import requests
import os

load_dotenv()

app = Flask(__name__)

API_BASE_URL = os.environ.get("API_BASE_URL")
API_KEY = os.environ.get("API_KEY")
API_KEY_PARAM = os.environ.get("API_KEY_PARAM", "api-key")
API_KEY_HEADER = os.environ.get("API_KEY_HEADER")
API_DEFAULT_LIMIT = os.environ.get("API_DEFAULT_LIMIT", "5000")

# Cache: 15 minutes TTL
cache = TTLCache(maxsize=200, ttl=60 * 15)

# Helper to convert dict to hashable tuple for caching
def dict_to_tuple(d):
    return tuple(sorted(d.items()))

@cached(cache, key=lambda params: dict_to_tuple(params))
def fetch_from_api(params):
    if not API_BASE_URL:
        raise ValueError("API_BASE_URL is not configured in the environment.")

    query = params.copy()
    headers = {}

    if API_KEY:
        if API_KEY_HEADER:
            headers[API_KEY_HEADER] = API_KEY
        else:
            query.setdefault(API_KEY_PARAM, API_KEY)

    query.setdefault("format", "json")
    query.setdefault("limit", API_DEFAULT_LIMIT)

    response = requests.get(API_BASE_URL, params=query, headers=headers, timeout=20)
    response.raise_for_status()
    return response.json()

@app.route("/")
def home():
    return jsonify({
        "message": "Mandi Connect Render backend is running.",
        "endpoints": ["/health", "/schema", "/options", "/prices"]
    })

@app.route("/health")
def health():
    return jsonify({
        "api_base_url": API_BASE_URL,
        "api_key_loaded": bool(API_KEY),
        "api_key_mode": "header" if API_KEY_HEADER else "query",
        "api_key_param": None if API_KEY_HEADER else API_KEY_PARAM,
        "default_limit": API_DEFAULT_LIMIT,
        "status": "ok"
    })

@app.route("/schema")
def schema():
    data = fetch_from_api({"limit": 1})
    records = data.get("records", [])

    if not records:
        return jsonify({"error": "No dataset records found."}), 404

    example_record = records[0]
    return jsonify({
        "field_count": len(example_record),
        "fields": list(example_record.keys()),
        "example_record": example_record,
    })

@app.route("/options")
def options():
    data = fetch_from_api({})
    records = data.get("records", [])

    districts = set()
    markets = set()
    commodities = set()

    for record in records:
        if record.get("District"):
            districts.add(record["District"])
        if record.get("Market"):
            markets.add(record["Market"])
        if record.get("Commodity"):
            commodities.add(record["Commodity"])

    return jsonify({
        "districts": sorted(districts),
        "markets": sorted(markets),
        "commodities": sorted(commodities),
    })

@app.route("/prices")
def prices():
    query = {}
    state = request.args.get("state")
    if state:
        query["filters[State]"] = state

    commodity = request.args.get("commodity")
    if commodity:
        query["filters[Commodity]"] = commodity

    district = request.args.get("district")
    if district:
        query["filters[District]"] = district

    market = request.args.get("market")
    if market:
        query["filters[Market]"] = market

    arrival_date = request.args.get("arrival_date")
    if arrival_date:
        query["filters[Arrival_Date]"] = arrival_date

    data = fetch_from_api(query)
    records = data.get("records", [])

    normalized = [
        {
            "state": record.get("State"),
            "district": record.get("District"),
            "market": record.get("Market"),
            "commodity": record.get("Commodity"),
            "variety": record.get("Variety"),
            "arrival_date": record.get("Arrival_Date"),
            "min_price": record.get("Min_Price"),
            "max_price": record.get("Max_Price"),
            "modal_price": record.get("Modal_Price"),
        }
        for record in records
    ]

    return jsonify({"records": normalized})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
