
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "5000"))

SDP_REQUESTS_URL = os.getenv("SDP_REQUESTS_URL", "").rstrip("/")
SDP_ACCOUNTS_URL = os.getenv("SDP_ACCOUNTS_URL", "").rstrip("/")
SDP_CLIENT_ID = os.getenv("SDP_CLIENT_ID", "")
SDP_CLIENT_SECRET = os.getenv("SDP_CLIENT_SECRET", "")
SDP_ACCESS_TOKEN = os.getenv("SDP_ACCESS_TOKEN", "")
SDP_REFRESH_TOKEN = os.getenv("SDP_REFRESH_TOKEN", "")
SDP_REQUESTER_EMAIL = os.getenv("SDP_REQUESTER_EMAIL", "")
SDP_INCIDENT_TEMPLATE = os.getenv("SDP_INCIDENT_TEMPLATE", "")

SNOW_BASE_URL = os.getenv("SNOW_BASE_URL", "").rstrip("/")
SNOW_USERNAME = os.getenv("SNOW_USERNAME", "")
SNOW_PASSWORD = os.getenv("SNOW_PASSWORD", "")
SNOW_CALLER_ID = os.getenv("SNOW_CALLER_ID", "")

WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")

MAPPING_FILE = BASE_DIR / "data" / "incident-mapping.json"

REQUEST_TIMEOUT = 30


# Automatic incident synchronization
SYNC_ENABLED = os.getenv(
    "SYNC_ENABLED", "false"
).lower() == "true"

SYNC_INTERVAL = int(
    os.getenv("SYNC_INTERVAL", "30")
)

SYNC_BATCH_SIZE = int(
    os.getenv("SYNC_BATCH_SIZE", "50")
)

SYNC_TEST_PREFIX = os.getenv(
    "SYNC_TEST_PREFIX", "AUTO-SYNC-TEST"
)
# Incident cross-reference fields
SDP_SNOW_NUMBER_FIELD = os.getenv(
    "SDP_SNOW_NUMBER_FIELD", ""
)

SNOW_SDP_REQUEST_ID_FIELD = os.getenv(
    "SNOW_SDP_REQUEST_ID_FIELD", ""
)

AUTO_UPDATE_ENABLED = os.getenv(
    "AUTO_UPDATE_ENABLED", "false"
).lower() == "true"