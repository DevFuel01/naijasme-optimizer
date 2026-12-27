# Captures full-page screenshots of every NaijaSME Optimizer module using an
# isolated HEADLESS Chrome instance (separate temp profile; never touches the
# user's open browser). Requires the server running at http://127.0.0.1:8000.
#
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\capture_screenshots.ps1

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
$outDir = Join-Path $root "screenshots"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$chrome = @(
  "C:\Program Files\Google\Chrome\Application\chrome.exe",
  "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
  "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
  "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $chrome) { throw "No Chrome/Edge executable found." }

$profileDir = Join-Path $env:TEMP "naijasme_headless_profile"
$base = "http://127.0.0.1:8000/"

$pages = [ordered]@{
  "00_platform_overview"       = "landing"
  "01_executive_dashboard"     = "dashboard"
  "02_business_profile"        = "business"
  "03_product_inventory"       = "products"
  "04_supplier_management"     = "suppliers"
  "05_demand_forecasting"      = "forecasting"
  "06_mathematical_calculator" = "calculator"
  "07_optimization_engine"     = "optimizer"
  "08_capital_allocation"      = "capital"
  "09_scenario_laboratory"     = "scenarios"
  "10_sensitivity_analysis"    = "sensitivity"
  "11_monte_carlo_simulation"  = "montecarlo"
  "12_baseline_comparison"     = "baseline"
  "13_inventory_monitoring"    = "monitoring"
  "14_cost_financial_analysis" = "financial"
  "15_validation_center"       = "validation"
  "16_research_methodology"    = "research"
  "17_reports_exports"         = "reports"
  "18_data_management"         = "data_mgmt"
  "19_user_access_management"  = "users"
  "20_system_administration"   = "sysadmin"
}

foreach ($name in $pages.Keys) {
  $file = Join-Path $outDir "$name.png"
  $url = "$base#$($pages[$name])"
  Write-Output "Capturing $name -> $url"
  & $chrome --headless=new --disable-gpu --hide-scrollbars --no-first-run `
    --no-default-browser-check --disable-extensions `
    "--user-data-dir=$profileDir" --window-size=1440,2600 `
    --virtual-time-budget=45000 "--screenshot=$file" $url 2>&1 | Out-Null
  if (Test-Path $file) {
    Write-Output ("  OK  {0:N0} KB" -f ((Get-Item $file).Length / 1KB))
  } else {
    Write-Output "  FAILED"
  }
}
Write-Output "Screenshots saved to $outDir"
