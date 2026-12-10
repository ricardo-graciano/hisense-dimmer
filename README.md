# Hisense Dimmer

Turn the display light on a Hisense AS-09TW2RLDTT00 air conditioner on or off from an iPhone. A Siri shortcut sends an authenticated HTTPS request to a second-generation Firebase Cloud Function. The function runs Python 3.13 and sets the `t_dimmer` property through the unofficial [ConnectLife library](https://github.com/oyvindwe/connectlife).

## Device compatibility

Physical tests on a unit with device type `009` and feature code `105` confirmed that the string `"1"` turns the display light on and `"0"` turns it off. Both commands were tested with the light initially on and initially off. The unit does not report `t_dimmer` in its status, so an HTTP 200 response confirms that the gateway accepted the command. Other variants can use the values in reverse. [Test results for variant 009-128](https://github.com/oyvindwe/connectlife-ha/issues/625)

## Local setup and tests

From the repository root on macOS or Linux, create a virtual environment and run the test suite.

```sh
python3.13 -m venv functions/venv
source functions/venv/bin/activate
python -m pip install -r functions/requirements.txt pytest
python -m pytest -q
```

The automated tests use a mock client. To identify and verify your own unit:

1. Run `python discovery.py` and enter your ConnectLife credentials at the prompts. Match the device name and room in the app to the model on the unit's label before selecting it. Discovery saves the inventory and a private reference containing the device ID and PUID under `.private/diagnostics/` by default. Use `HISENSE_DIAGNOSTICS` to choose another directory.
2. With the display in view, run `python display_test.py`. Record whether the light is on or off before and after each command. Type `send` to authorize each individual write.
3. After confirming both commands on your unit, generate the device identity hash from the repository root with the virtual environment active.

```sh
PYTHONPATH=functions python - <<'PY'
from pathlib import Path

from discovery import diagnostics_directory, read_reference
from services.device_registry import identity_digest

device = read_reference(diagnostics_directory())
pin = identity_digest(device["deviceId"], device["puid"])
Path("functions/device.sha256").write_text(pin + "\n")
PY
```

For each command, the function checks the hash and the expected variant against the account inventory. To switch units, repeat discovery and physical verification before replacing the hash and redeploying.

## Firebase deployment

Use a Firebase project with the Blaze plan active. The included configuration uses the São Paulo region (`southamerica-east1`), scales from zero to one instance, and handles one request per instance at a time. Set a budget alert for your expected usage. [Firebase deployment guide](https://firebase.google.com/docs/functions/get-started)

1. Install the Firebase CLI, then run `firebase login` and `firebase use --add` to select your project.
2. In the project's IAM settings, create the runtime service account `hisense-dimmer@YOUR_PROJECT_ID.iam.gserviceaccount.com`. The identity deploying the function needs permission to use that account.
3. Store the following secrets using the CLI prompts. Use a long, randomly generated value for `API_ACCESS_TOKEN`. Grant the runtime service account the `roles/secretmanager.secretAccessor` role on each secret.

   ```sh
   firebase functions:secrets:set CONNECTLIFE_EMAIL
   firebase functions:secrets:set CONNECTLIFE_PASSWORD
   firebase functions:secrets:set API_ACCESS_TOKEN
   ```

4. With `functions/device.sha256` in place and the tests passing, deploy the function.

   ```sh
   firebase deploy --only functions:hisense-dimmer:hisense_display
   ```

## HTTP API

Append the path to the function's HTTPS URL from the deployment output.

| Method | Path | Authentication | Result |
|---|---|---|---|
| GET | `/health` | Public | Returns `{"status":"ok"}` without contacting the device |
| GET | `/devices` | Bearer token | Verifies the configured unit and returns its model |
| POST | `/dimmer/off` | Bearer token | Requests that the display light turn off |
| POST | `/dimmer/on` | Bearer token | Requests that the display light turn on |

Both POST endpoints accept an empty body or an empty JSON object (`{}`). The function selects the device from its internal configuration and rejects query parameters. A missing or invalid bearer token returns HTTP 401.

## Apple Shortcuts and Siri

To add the command to an existing routine, open it in the Shortcuts app and add **Get Contents of URL**. Enter the function URL followed by `/dimmer/off` and select **POST**. Set the `Authorization` header to `Bearer` followed by a space and your token. Under **Request Body**, choose **JSON** and leave the field list empty. Use `/dimmer/on` to turn the display light on.
