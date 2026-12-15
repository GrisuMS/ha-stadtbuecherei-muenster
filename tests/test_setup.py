"""Setup test against Home Assistant's real device registry.

Needs the homeassistant package (2026.11 or newer); skipped without it.
"""

import asyncio
import logging
from types import MappingProxyType
from unittest.mock import AsyncMock, patch

import pytest

pytest.importorskip("homeassistant")

from homeassistant.config_entries import ConfigEntries, ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, frame
from homeassistant.loader import async_setup as async_setup_loader

from custom_components.stadtbuecherei_muenster import async_setup_entry
from custom_components.stadtbuecherei_muenster.api import (
    AccountData,
    StadtbuechereiClient,
)
from custom_components.stadtbuecherei_muenster.const import DOMAIN, MANUFACTURER


async def _setup_empty_account(config_dir: str) -> list[tuple[str, str]]:
    """Set up an account without loans and return its devices."""
    hass = HomeAssistant(config_dir)
    try:
        hass.config_entries = ConfigEntries(hass, {})
        async_setup_loader(hass)
        frame.async_setup(hass)
        dr.async_setup(hass)
        await dr.async_load(hass, load_empty=True)
        entry = ConfigEntry(
            data={CONF_USERNAME: "1", CONF_PASSWORD: "x"},
            discovery_keys=MappingProxyType({}),
            domain=DOMAIN,
            minor_version=1,
            options={},
            source="user",
            state=ConfigEntryState.SETUP_IN_PROGRESS,
            subentries_data=None,
            title="Ausweis 1",
            unique_id="1",
            version=1,
        )
        hass.config_entries._entries[entry.entry_id] = entry
        with (
            # No network: the client is replaced below, so no session is needed.
            patch("custom_components.stadtbuecherei_muenster.create_session"),
            patch.object(
                StadtbuechereiClient,
                "async_get_account",
                return_value=AccountData(loans={}, reservations=[], fees=[]),
            ),
            patch.object(
                hass.config_entries, "async_forward_entry_setups", AsyncMock()
            ),
        ):
            assert await async_setup_entry(hass, entry)
        return [
            (device.name, device.manufacturer)
            for device in dr.async_entries_for_config_entry(
                dr.async_get(hass), entry.entry_id
            )
        ]
    finally:
        await hass.async_stop(force=True)


def test_account_device_without_deprecated_api(
    tmp_path, caplog: pytest.LogCaptureFixture
) -> None:
    """Setup creates the account device without a deprecation report."""
    caplog.set_level(logging.WARNING)
    assert asyncio.run(_setup_empty_account(str(tmp_path))) == [
        ("Stadtbücherei Münster (Ausweis 1)", MANUFACTURER)
    ]
    assert "Detected that custom integration" not in caplog.text
