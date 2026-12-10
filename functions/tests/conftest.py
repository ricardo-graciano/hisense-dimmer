from unittest.mock import AsyncMock

import pytest
from flask import request, Flask

import main
from config import MODEL
from services import dimmer_service
from services.device_registry import identity_digest


@pytest.fixture
def service(monkeypatch, tmp_path):
    api = AsyncMock()
    api.get_appliances_json.return_value = [{"deviceId": "dev", "puid": "unit", "deviceTypeCode": "009",
                                            "deviceFeatureCode": "105", "deviceModel": MODEL, "offlineState": 1}]
    pin = tmp_path / "pin"
    pin.write_text(identity_digest("dev", "unit"))
    monkeypatch.setattr(dimmer_service, "DEVICE_PIN", pin)
    monkeypatch.setattr(dimmer_service, "client", lambda: api)
    monkeypatch.setenv("API_ACCESS_TOKEN", "local-test")
    monkeypatch.setattr(main, "last_command", None)
    app = Flask(__name__)
    app.add_url_rule("/<path:path>", view_func=lambda path: main.hisense_display(request),
                     methods=["GET", "POST", "PUT"])
    return app.test_client(), api


@pytest.fixture
def auth():
    return {"Authorization": "Bearer local-test"}
