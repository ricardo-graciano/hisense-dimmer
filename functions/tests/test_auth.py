import pytest


@pytest.mark.parametrize("header", ["", "Bearer", "Basic local-test", "Bearer wrong", "Bearer é"])
def test_requires_bearer(service, header):
    client, sdk = service
    for method, path in [(client.get, "/devices"), (client.post, "/dimmer/on"), (client.post, "/dimmer/off")]:
        assert method(path, headers={"Authorization": header}).status_code == 401
    sdk.get_appliances_json.assert_not_awaited()


def test_health_and_invalid_routes(service, auth):
    client, sdk = service
    assert client.get("/health").json == {"status": "ok"}
    assert client.post("/health").status_code == 405
    assert client.get("/dimmer/off", headers=auth).status_code == 405
    assert client.post("/dimmer/other", headers=auth).status_code == 404
    assert client.get("/devices?deviceId=x", headers=auth).status_code == 400
    assert client.post("/dimmer/off", headers=auth, json={"deviceId": "other"}).status_code == 400
    sdk.get_appliances_json.assert_not_awaited()
