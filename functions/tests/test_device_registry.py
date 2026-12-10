import pytest


@pytest.mark.parametrize("change", [{"deviceId": "other"}, {"puid": "other"}, {"deviceFeatureCode": "128"},
                                    {"deviceTypeCode": "008"}, {"deviceModel": "other"}, {"offlineState": 0}])
def test_mismatch(service, auth, change):
    client, sdk = service
    sdk.get_appliances_json.return_value[0].update(change)
    assert client.post("/dimmer/on", headers=auth).status_code == 503
    sdk.update_appliance.assert_not_awaited()


@pytest.mark.parametrize("field", ["deviceId", "puid"])
def test_ambiguous(service, auth, field):
    client, sdk = service
    rows = sdk.get_appliances_json.return_value
    rows.append({field: rows[0][field]})
    assert client.post("/dimmer/off", headers=auth).status_code == 503
    sdk.update_appliance.assert_not_awaited()


def test_sanitized_inventory(service, auth):
    client, sdk = service
    assert client.get("/devices", headers=auth).json == {"devices": [{"model": "AS-09TW2RLDTT00"}]}
    sdk.update_appliance.assert_not_awaited()
