"""Constants for the OpenWebUI integration."""

DOMAIN = "openwebui"

CONF_MODEL = "model"
CONF_TEMPERATURE = "temperature"
CONF_PROMPT = "prompt"

DEFAULT_VERIFY_SSL = True
DEFAULT_TEMPERATURE = 0.7
DEFAULT_PROMPT = (
    "Du bist ein hilfreicher Sprachassistent für ein Smart Home. "
    "Antworte kurz und präzise, deine Antworten werden vorgelesen."
)

# Timeouts in seconds. LLM answers can take a while, especially over the internet.
TIMEOUT_DEFAULT = 15
TIMEOUT_CHAT = 120

# Number of previous user turns sent to the model (system prompt is always kept).
MAX_HISTORY_TURNS = 10

# Max model round trips per request when the model calls Home Assistant tools.
MAX_TOOL_ITERATIONS = 10
