from config import ALPHA_VANTAGE_KEY
import requests

print("Key loaded:", "YES - key found" if ALPHA_VANTAGE_KEY else "NO - still empty")

url    = "https://www.alphavantage.co/query"
params = {
    "function": "GLOBAL_QUOTE",
    "symbol":   "AAPL",
    "apikey":   ALPHA_VANTAGE_KEY
}

r = requests.get(url, params=params, timeout=10)
data = r.json().get("Global Quote", {})
print("Price:", data.get("05. price", "no data"))
print("Change:", data.get("09. change", "no data"))