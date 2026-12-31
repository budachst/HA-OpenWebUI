"""Fixtures for Open WebUI tests."""

import pytest
from homeassistant.setup import async_setup_component


@pytest.fixture(autouse=True)
async def setup_core(hass, enable_custom_integrations):
    """Enable custom_components and set up the core component (always loaded in real HA)."""
    assert await async_setup_component(hass, "homeassistant", {})
    yield
