"""Constants for the Open WebUI integration."""

DOMAIN = "openwebui"

CONF_MODEL = "model"
CONF_TEMPERATURE = "temperature"
CONF_PROMPT = "prompt"

DEFAULT_VERIFY_SSL = True
DEFAULT_TEMPERATURE = 0.7

# Suggested system prompt by base language, English is the fallback.
DEFAULT_PROMPTS = {
    "de": (
        "Du bist ein hilfreicher Sprachassistent für ein Smart Home. "
        "Antworte kurz und präzise, deine Antworten werden vorgelesen."
    ),
    "en": (
        "You are a helpful voice assistant for a smart home. "
        "Answer briefly and precisely in the language of the user, "
        "your answers are read aloud."
    ),
}


def base_language(language: str) -> str:
    """Return the language without region, e.g. "de" for "de-CH"."""
    return language.replace("_", "-").split("-")[0].lower()


def default_prompt(language: str) -> str:
    """Return the suggested system prompt for a language."""
    return DEFAULT_PROMPTS.get(base_language(language), DEFAULT_PROMPTS["en"])


# Timeouts in seconds. LLM answers can take a while, especially over the internet.
TIMEOUT_DEFAULT = 15
TIMEOUT_CHAT = 120

# Number of previous user turns sent to the model (system prompt is always kept).
MAX_HISTORY_TURNS = 10

# Max model round trips per request when the model calls Home Assistant tools.
MAX_TOOL_ITERATIONS = 10
