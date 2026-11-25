# OpenWebUI Voice Assistant Integration for Home Assistant

This integration allows you to use OpenWebUI as a voice assistant in Home Assistant. It enables voice-controlled device management and conversational interactions similar to other voice assistant integrations.

## Features

- Voice-controlled device management
- Conversational interactions with OpenWebUI
- Support for various LLMs (OpenAI, Ollama, etc.)
- Integration with Home Assistant's voice assistant framework

## Installation

1. Copy the `openwebui` folder to your Home Assistant's `custom_components` directory
2. Restart Home Assistant
3. Go to Settings → Devices & Services → Add Integration
4. Search for "OpenWebUI" and configure the integration

## Configuration

After adding the integration, you can configure:

- **Host**: IP address of your OpenWebUI instance (default: localhost)
- **Port**: Port of your OpenWebUI instance (default: 8080)
- **API Key**: Authentication key if required
- **Model**: LLM model to use (default: gpt-4)
- **Temperature**: Response randomness (0.0-1.0, default: 0.7)

## Usage

Once configured, you can use the OpenWebUI voice assistant just like any other voice assistant in Home Assistant:

1. Activate voice assistant (via button or voice command)
2. Speak your commands (e.g., "Turn on the living room lights")
3. Receive responses from OpenWebUI

## Development

This integration follows Home Assistant's component structure and uses:
- Home Assistant's voice assistant framework
- HTTP communication with OpenWebUI API
- Standard Home Assistant configuration flows

## Support

For issues or feature requests, please open an issue on the GitHub repository.