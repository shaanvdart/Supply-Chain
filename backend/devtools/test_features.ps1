$base = "http://localhost:8001"

function Test-Endpoint($method, $uri, $body=$null) {
    Write-Host "Testing $method $uri" -NoNewline
    try {
        if ($body) {
            $resp = Invoke-RestMethod -Method $method -Uri "$base$uri" -Body ($body | ConvertTo-Json -Depth 5) -ContentType "application/json" -ErrorAction Stop
        } else {
            $resp = Invoke-RestMethod -Method $method -Uri "$base$uri" -ErrorAction Stop
        }
        Write-Host " [OK] " -ForegroundColor Green
        return $true
    } catch {
        Write-Host " [FAILED] $_" -ForegroundColor Red
        return $false
    }
}

Write-Host "--- VALIDATING ALL BACKEND FEATURES ---" -ForegroundColor Cyan

# 1. Promotional Analysis
Test-Endpoint "POST" "/api/promotional-forecast" @{
    sku_id="HUG4944"; location="USA-Northeast"; channel="Online";
    start_date="2026-02-01"; end_date="2026-03-01"
}

# 2. Ad-Hoc Forecast
Test-Endpoint "POST" "/api/adhoc-adjustment" @{
    sku_id="HUG4944"; location="USA-Northeast"; channel="Online"; 
    target_date="2026-03-01"; current_forecast=100; new_forecast_value=120;
    adjustment_type="absolute"; adjustment_value=120; reason_category="manual"; notes="Test"
}

# 3. Current Forecast
try {
    Write-Host "Testing GET /api/current-forecast" -NoNewline
    $resp = Invoke-RestMethod -Method GET -Uri "$base/api/current-forecast?sku_id=HUG4944&location=USA&channel=Online&target_date=2026-03-01" -ErrorAction Stop
    Write-Host " [OK]" -ForegroundColor Green
} catch {
    Write-Host " [FAILED] $_" -ForegroundColor Red
}

# 4. Customer Orders Options
try {
    Write-Host "Testing GET /api/customer-orders/options" -NoNewline
    $resp = Invoke-RestMethod -Method GET -Uri "$base/api/customer-orders/options?column=customer_id" -ErrorAction Stop
    Write-Host " [OK]" -ForegroundColor Green
} catch {
    Write-Host " [FAILED] $_" -ForegroundColor Red
}

# 5. Customer Orders Predict
Test-Endpoint "POST" "/api/customer-orders/predict" @{
    start="2026-01-01"; end="2026-02-01"; min_qty=0;
    products=@("HUG4944"); customers=@("CUST1")
}

# 6. Alerts
Test-Endpoint "POST" "/api/alerts/generate" @{
    start="2026-01-01"; end="2026-02-01"; 
    thresholds=@{z_spike=2.0; pct_spike=0.6; z_ecom_spike=3.0; inventory_days_low=3.0}
}
