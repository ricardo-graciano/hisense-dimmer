from pathlib import Path

from firebase_functions.params import SecretParam

MODEL = "AS-09TW2RLDTT00"
REGION = "southamerica-east1"
DEVICE_PIN = Path(__file__).with_name("device.sha256")
EMAIL = SecretParam("CONNECTLIFE_EMAIL")
PASSWORD = SecretParam("CONNECTLIFE_PASSWORD")
TOKEN = SecretParam("API_ACCESS_TOKEN")
