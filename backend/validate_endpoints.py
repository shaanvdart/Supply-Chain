import requests
import json

BASE_URL = "http://localhost:8001"

def test_endpoint(name, method, url, data=None):
    print(f"Testing {name} ({method} {url})...")
    try:
        if method == "POST":
            resp = requests.post(f"{BASE_URL}{url}", json=data)
        else:
            resp = requests.get(f"{BASE_URL}{url}")
            
        if resp.status_code == 200:
            print("  [OK]")
            return True
        else:
            print(f"  [FAILED] {resp.status_code}")
            try:
                print("  Response:", resp.json())
            except:
                print("  Response:", resp.text)
            return False
    except Exception as e:
        print(f"  [ERROR] {e}")
        return False

print("validate_endpoints.py started")

# 1. Promotional
test_endpoint("Promotional", "POST", "/api/promotional-forecast", {
    "sku_id": "HUG4944", 
    "location": "USA-Northeast",
    "forecast_days": 30
})

# 2. Ad-Hoc
test_endpoint("Ad-Hoc", "POST", "/api/adhoc-adjustment", {
    "sku_id": "HUG4944", 
    "location": "USA-Northeast", 
    "channel": "Online", 
    "target_date": "2026-03-01", 
    "current_forecast": 100, 
    "new_forecast_value": 120,
    "adjustment_type": "absolute", 
    "adjustment_value": 120, 
    "reason_category": "manual"
})

# 3. Current Forecast
test_endpoint("Current Forecast", "GET", "/api/current-forecast?sku_id=HUG4944&location=USA&channel=Online&target_date=2026-03-01")

# 4. Customer Orders Options
test_endpoint("Options", "GET", "/api/customer-orders/options?column=customer_id")

# 5. Customer Orders Predict
test_endpoint("Predict", "POST", "/api/customer-orders/predict", {
    "start": "2026-01-01", 
    "end": "2026-02-01", 
    "min_qty": 0
})

# 6. Alerts
test_endpoint("Alerts", "POST", "/api/alerts/generate", {
    "start": "2026-01-01", 
    "end": "2026-02-01", 
    "thresholds": {"z_spike": 2.0}
})
