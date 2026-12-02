"""Prepare an owner in a stopped, disposable Home Assistant Core."""

import asyncio
import logging

from homeassistant.auth import auth_manager_from_config
from homeassistant.auth.const import GROUP_ID_ADMIN
from homeassistant.components.onboarding import OnboardingStorage, STORAGE_KEY, STORAGE_VERSION
from homeassistant.components.onboarding.const import STEPS
from homeassistant.config_entries import ConfigEntries
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er


async def main():
    hass = HomeAssistant("/config")
    hass.config_entries = ConfigEntries(hass, {})
    await hass.config_entries.async_initialize()
    dr.async_setup(hass)
    await asyncio.gather(dr.async_load(hass), er.async_load(hass))
    hass.auth = await auth_manager_from_config(hass, [{"type": "homeassistant"}], [])
    provider = hass.auth.auth_providers[0]
    await provider.async_initialize()
    provider.data.add_auth("nvr_lab_owner", LAB_PASSWORD)
    await provider.data.async_save()
    user = await hass.auth.async_create_user("Mini NVR lab owner", group_ids=[GROUP_ID_ADMIN])
    credential = await provider.async_get_or_create_credentials({"username": "nvr_lab_owner"})
    await hass.auth.async_link_user(user, credential)
    assert user.is_owner
    await OnboardingStorage(hass, STORAGE_VERSION, STORAGE_KEY, private=True).async_save(
        {"done": list(STEPS)}
    )
    logging.getLogger("homeassistant.core").setLevel(logging.WARNING)
    await hass.async_stop()
    print(user.id)


asyncio.run(main())
