# Open WebUI Conversation Agent for Home Assistant

Uses an [Open WebUI](https://openwebui.com) instance as a conversation agent in Home Assistant's
Assist pipelines (text and voice). Open WebUI can run in your local network or on the internet.

## Installation

### HACS

1. **HACS → ⋮ → Custom repositories**: add `https://github.com/budachst/HA-OpenWebUI`
   with type **Integration**.
2. Search for **Open WebUI** in HACS, download it and restart Home Assistant.
3. **Settings → Devices & services → Add integration → Open WebUI.**

### Manual

1. Copy `custom_components/openwebui` into the `custom_components` folder of your Home Assistant config.
2. Restart Home Assistant.
3. **Settings → Devices & services → Add integration → Open WebUI.**

Configuration is UI-only; remove any `openwebui:` entry from `configuration.yaml`.

## Configuration

**Step 1 – Connection**

| Field | Description |
|---|---|
| URL | Base URL incl. protocol. LAN: `http://192.168.1.10:3000`. Internet: `https://chat.example.com` (port only if not 443; a path prefix like `https://example.com/openwebui` is allowed). |
| API key | Open WebUI → Settings → Account → API keys. |
| Verify SSL certificate | Keep enabled for public hosts. Disable only for LAN hosts with a self-signed certificate. |

**Step 2 – Model**: name of the agent (the entity IDs are derived from it), model (loaded from the instance), temperature, system prompt and
**Control Home Assistant** (see below).
Model settings can be changed later via **Configure**; URL and API key via **Reconfigure**.

### Several models from one instance

Add the integration once per model with the same URL and a different name, e.g. "Llama" and
"Qwen". Each entry is its own conversation agent with its own model, prompt and settings.
URL and API key are stored per entry, so change them in each entry if they change.

### Open WebUI on the internet

- Use HTTPS with a valid certificate (e.g. Let's Encrypt via your reverse proxy).
- The reverse proxy must pass `/api/*` and `/health` through, including the `Authorization` header.
- Auth portals in front of Open WebUI (Authelia, Cloudflare Access, …) block API calls – exclude
  `/api/` from them. The setup dialog reports "cannot connect" if it receives an HTML page instead of JSON.
- Answers can take longer over the internet; the request timeout is 120 s.

## Use as voice assistant

**Settings → Voice assistants →** add or edit an assistant and select **Open WebUI** as
*Conversation agent*, plus speech-to-text and text-to-speech engines of your choice.
Enable **Prefer handling commands locally** so device commands ("turn on the kitchen light")
are handled by Home Assistant and everything else goes to Open WebUI.

## Controlling Home Assistant

With **Control Home Assistant** set to *Assist*, every request sends the entities exposed to
Assist (with areas and states) and Home Assistant's tools (turn on/off, set brightness, get state, …)
to the model as OpenAI `tools`. Tool calls returned by the model are executed by Home Assistant and
the results are sent back until the model answers.

- Choose which entities the model may see and control under
  **Settings → Voice assistants → Expose**.
- The model behind Open WebUI must support tool calling (e.g. Llama 3.1+, Qwen 2.5+, GPT-4o).
  Small models may call tools unreliably.
- Do not attach Home Assistant tools to the model inside Open WebUI as well; Home Assistant
  provides them.
- Existing installations: enable the option via **Configure**.

## Entities

- `conversation.<name>` – the conversation agent
- `binary_sensor.<name>_connectivity` – whether the instance is reachable (`/health`, every 60 s)

## Development

```bash
python3.14 -m venv .venv && . .venv/bin/activate
tests/install.sh
python -m pytest
```

Pushing a tag like `v2.2.2` creates the GitHub release HACS offers as an update. The tag must
match `version` in `manifest.json`.

## License

[MIT](LICENSE). The icon in `custom_components/openwebui/brand` is the logo of
[Open WebUI](https://openwebui.com), belongs to its owners and is not covered by this license.
