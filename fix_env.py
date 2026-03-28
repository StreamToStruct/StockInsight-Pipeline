import os
from pathlib import Path

# Find where Python is actually looking for .env
print("Python is running from:", os.getcwd())
print(".env exists here:", os.path.exists(".env"))
print(".env full path:", Path(".env").resolve())

# Force load from the correct folder
from dotenv import load_dotenv
load_dotenv(dotenv_path=r"F:\stock_tracker\.env")

key = os.getenv("ALPHA_VANTAGE_KEY")
print("Key after force load:", key)