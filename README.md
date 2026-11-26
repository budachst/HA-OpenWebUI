# OpenWebUI Conversation Agent for Home Assistant

Uses an [Open WebUI](https://openwebui.com) instance as a conversation agent in Home Assistant's
Assist pipelines (text and voice). Open WebUI can run in your local network or on the internet.

## Installation

1. Copy `custom_components/openwebui` into the `custom_components` folder of your Home Assistant config.
2. Restart Home Assistant.
3. **Settings → Devices & services → Add integration → OpenWebUI.**

Configuration is UI-only; remove any `openwebui:` entry from `configuration.yaml`.

## Configuration

**Step 1 – Connection**

| Field | Description |
|---|---|
| URL | Base URL incl. protocol. LAN: `http://192.168.1.10:3000`. Internet: `https://chat.example.com` (port only if not 443; a path prefix like `https://example.com/openwebui` is allowed). |
| API key | Open WebUI → Settings → Account → API keys. |
| Verify SSL certificate | Keep enabled for public hosts. Disable only for LAN hosts with a self-signed certificate. |

**Step 2 – Model**: model (loaded from the instance), temperature and system prompt.
These can be changed later via **Configure**; URL and API key via **Reconfigure**.

### Open WebUI on the internet

- Use HTTPS with a valid certificate (e.g. Let's Encrypt via your reverse proxy).
- The reverse proxy must pass `/api/*` and `/health` through, including the `Authorization` header.
- Auth portals in front of Open WebUI (Authelia, Cloudflare Access, …) block API calls – exclude
  `/api/` from them. The setup dialog reports "cannot connect" if it receives an HTML page instead of JSON.
- Answers can take longer over the internet; the request timeout is 120 s.

## Use as voice assistant

**Settings → Voice assistants →** add or edit an assistant and select **OpenWebUI** as
*Conversation agent*, plus speech-to-text and text-to-speech engines of your choice.
Enable **Prefer handling commands locally** so device commands ("turn on the kitchen light")
are handled by Home Assistant and everything else goes to Open WebUI.

## Entities

- `conversation.openwebui_…` – the conversation agent
- `binary_sensor.openwebui_…_connectivity` – whether the instance is reachable (`/health`, every 60 s)

## Development

```bash
pip install pytest-homeassistant-custom-component
pytest
```
