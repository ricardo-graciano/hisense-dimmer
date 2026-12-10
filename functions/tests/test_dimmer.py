import pytest
from connectlife.api import LifeConnectAuthError, LifeConnectError


@pytest.mark.parametrize(("action", "value"), [("on", "1"), ("off", "0")])
def test_accepted_and_debounced(service, auth, action, value):
    client, sdk = service
    result = client.post(f"/dimmer/{action}", headers=auth)
    assert result.status_code == 200
    assert result.json == {"success": True, "command": f"dimmer_{action}", "device": "AS-09TW2RLDTT00"}
    assert client.post(f"/dimmer/{action}", headers=auth).status_code == 429
    sdk.update_appliance.assert_awaited_once_with("unit", {"t_dimmer": value})


@pytest.mark.parametrize(("problem", "status"), [(TimeoutError(), 503), (LifeConnectError("private"), 502),
                                                (LifeConnectError("private", status=429), 429)])
def test_failed_write(service, auth, problem, status):
    client, sdk = service
    sdk.update_appliance.side_effect = problem
    result = client.post("/dimmer/off", headers=auth)
    assert result.status_code == status
    assert "private" not in result.text
    assert "success" not in result.json


def test_connectlife_login_failure(service, auth):
    client, sdk = service
    sdk.get_appliances_json.side_effect = LifeConnectAuthError("private")
    assert client.post("/dimmer/on", headers=auth).status_code == 502
    sdk.update_appliance.assert_not_awaited()


@pytest.mark.parametrize(("action", "value"), [("off", "0"), ("on", "1")])
@pytest.mark.parametrize("body", [b"{}", b"{\n  }\n"])
def test_shortcuts_empty_json(service, auth, action, value, body):
    client, sdk = service
    response = client.post(f"/dimmer/{action}", headers=auth, content_type="application/json", data=body)
    assert response.status_code == 200
    sdk.update_appliance.assert_awaited_once_with("unit", {"t_dimmer": value})


@pytest.mark.parametrize(("mime", "body"), [
    ("application/json", b"null"), ("application/json", b"[]"), ("application/json", b"{"),
    ("application/json", b"{}{}"), ("application/json", b'{"deviceId":"another"}'),
    ("application/json", b"{}" + b" " * 1024 + b"x"), ("text/plain", b"{}"),
])
def test_rejects_other_shortcut_payloads(service, auth, mime, body):
    client, sdk = service
    assert client.post("/dimmer/off", headers=auth, content_type=mime, data=body).status_code == 400
    sdk.update_appliance.assert_not_awaited()
