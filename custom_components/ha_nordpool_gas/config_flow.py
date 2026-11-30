from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import (
    CONF_AREA,
    CONF_ELECTRICITY,
    CONF_GAS,
    CONF_GAS_EXCISE,
    CONF_TRANSFER_DAY,
    CONF_TRANSFER_DAY_END,
    CONF_TRANSFER_DAY_START,
    CONF_TRANSFER_FIXED,
    CONF_TRANSFER_MODE,
    CONF_TRANSFER_NIGHT,
    CONF_TRANSFER_WEEKENDS_NIGHT,
    CONF_VAT,
    DEFAULT_AREA,
    DEFAULT_ELECTRICITY,
    DEFAULT_GAS,
    DEFAULT_GAS_EXCISE,
    DEFAULT_TRANSFER_DAY,
    DEFAULT_TRANSFER_DAY_END,
    DEFAULT_TRANSFER_DAY_START,
    DEFAULT_TRANSFER_FIXED,
    DEFAULT_TRANSFER_MODE,
    DEFAULT_TRANSFER_NIGHT,
    DEFAULT_TRANSFER_WEEKENDS_NIGHT,
    DEFAULT_VAT,
    DOMAIN,
    TRANSFER_MODE_DAY_NIGHT,
    TRANSFER_MODE_FIXED,
    TRANSFER_MODE_NONE,
)

_AREA_OPTIONS = [
    SelectOptionDict(value="ee", label="Estonia"),
    SelectOptionDict(value="lv", label="Latvia"),
    SelectOptionDict(value="fi", label="Finland"),
    SelectOptionDict(value="lt", label="Lithuania"),
]

_TRANSFER_MODE_OPTIONS = [
    SelectOptionDict(value=TRANSFER_MODE_NONE, label="None"),
    SelectOptionDict(value=TRANSFER_MODE_FIXED, label="Fixed rate"),
    SelectOptionDict(value=TRANSFER_MODE_DAY_NIGHT, label="Day / Night rates"),
]

_NUM = NumberSelectorConfig(min=0, step=0.01, mode=NumberSelectorMode.BOX)
_NUM_PCT = NumberSelectorConfig(min=0, max=100, step=0.1, mode=NumberSelectorMode.BOX)
_NUM_HOUR = NumberSelectorConfig(min=0, max=23, step=1, mode=NumberSelectorMode.BOX)

_ERROR_NO_PRICES = "no_prices_selected"


def _prices_schema(defaults: Mapping[str, Any]) -> dict:
    """Return the fields choosing which prices to set up."""
    return {
        vol.Required(CONF_ELECTRICITY, default=defaults.get(CONF_ELECTRICITY, DEFAULT_ELECTRICITY)): BooleanSelector(),
        vol.Required(CONF_GAS, default=defaults.get(CONF_GAS, DEFAULT_GAS)): BooleanSelector(),
    }


def _user_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_AREA, default=defaults.get(CONF_AREA, DEFAULT_AREA)): SelectSelector(
                SelectSelectorConfig(options=_AREA_OPTIONS, mode=SelectSelectorMode.DROPDOWN)
            ),
            **_prices_schema(defaults),
        }
    )


def _settings_schema(defaults: Mapping[str, Any], electricity: bool, gas: bool) -> vol.Schema:
    """Return the price settings form, holding only the fields for the prices switched on."""
    fields: dict = {
        vol.Required(CONF_VAT, default=defaults.get(CONF_VAT, DEFAULT_VAT)): NumberSelector(_NUM_PCT),
    }
    if gas:
        fields[vol.Required(CONF_GAS_EXCISE, default=defaults.get(CONF_GAS_EXCISE, DEFAULT_GAS_EXCISE))] = (
            NumberSelector(_NUM)
        )
    if electricity:
        fields[vol.Required(CONF_TRANSFER_MODE, default=defaults.get(CONF_TRANSFER_MODE, DEFAULT_TRANSFER_MODE))] = (
            SelectSelector(SelectSelectorConfig(options=_TRANSFER_MODE_OPTIONS, mode=SelectSelectorMode.DROPDOWN))
        )
    return vol.Schema(fields)


def _fixed_schema(defaults: dict) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_TRANSFER_FIXED,
                default=defaults.get(CONF_TRANSFER_FIXED, DEFAULT_TRANSFER_FIXED),
            ): NumberSelector(_NUM),
        }
    )


def _day_night_schema(defaults: dict) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_TRANSFER_DAY, default=defaults.get(CONF_TRANSFER_DAY, DEFAULT_TRANSFER_DAY)): NumberSelector(_NUM),
            vol.Required(CONF_TRANSFER_NIGHT, default=defaults.get(CONF_TRANSFER_NIGHT, DEFAULT_TRANSFER_NIGHT)): NumberSelector(_NUM),
            vol.Required(CONF_TRANSFER_DAY_START, default=defaults.get(CONF_TRANSFER_DAY_START, DEFAULT_TRANSFER_DAY_START)): NumberSelector(_NUM_HOUR),
            vol.Required(CONF_TRANSFER_DAY_END, default=defaults.get(CONF_TRANSFER_DAY_END, DEFAULT_TRANSFER_DAY_END)): NumberSelector(_NUM_HOUR),
            vol.Required(
                CONF_TRANSFER_WEEKENDS_NIGHT,
                default=defaults.get(CONF_TRANSFER_WEEKENDS_NIGHT, DEFAULT_TRANSFER_WEEKENDS_NIGHT),
            ): BooleanSelector(),
        }
    )


def _any_prices(user_input: Mapping[str, Any]) -> bool:
    return bool(user_input[CONF_ELECTRICITY] or user_input[CONF_GAS])


class SpotPriceConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data: dict = {}

    async def async_step_user(self, user_input: dict | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_AREA])
            self._abort_if_unique_id_configured()
            if _any_prices(user_input):
                self._data.update(user_input)
                return await self.async_step_settings()
            errors["base"] = _ERROR_NO_PRICES
        return self.async_show_form(step_id="user", data_schema=_user_schema(user_input or {}), errors=errors)

    async def async_step_settings(self, user_input: dict | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(user_input)
            # Without electricity there is no transfer fee to ask for.
            transfer_mode = user_input.get(CONF_TRANSFER_MODE, TRANSFER_MODE_NONE)
            if transfer_mode == TRANSFER_MODE_FIXED:
                return await self.async_step_transfer_fixed()
            if transfer_mode == TRANSFER_MODE_DAY_NIGHT:
                return await self.async_step_transfer_day_night()
            return self._create_entry()
        return self.async_show_form(
            step_id="settings",
            data_schema=_settings_schema({}, self._data[CONF_ELECTRICITY], self._data[CONF_GAS]),
        )

    async def async_step_transfer_fixed(self, user_input: dict | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(user_input)
            return self._create_entry()
        return self.async_show_form(step_id="transfer_fixed", data_schema=_fixed_schema({}))

    async def async_step_transfer_day_night(self, user_input: dict | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(user_input)
            return self._create_entry()
        return self.async_show_form(step_id="transfer_day_night", data_schema=_day_night_schema({}))

    def _create_entry(self) -> ConfigFlowResult:
        area = self._data.get(CONF_AREA, DEFAULT_AREA).upper()
        return self.async_create_entry(title=f"Nordpool & EEX Spot Prices ({area})", data=self._data)

    @staticmethod
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> SpotPriceOptionsFlow:
        return SpotPriceOptionsFlow()


class SpotPriceOptionsFlow(config_entries.OptionsFlow):
    def __init__(self) -> None:
        self._data: dict = {}

    def _current(self, key: str, default):
        return self.config_entry.options.get(key, self.config_entry.data.get(key, default))

    async def async_step_init(self, user_input: dict | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if _any_prices(user_input):
                # Start from the saved options, so the settings of prices switched off
                # are still there if they are switched back on.
                self._data = {**self.config_entry.options, **user_input}
                return await self.async_step_settings()
            errors["base"] = _ERROR_NO_PRICES
        defaults = user_input or {
            CONF_ELECTRICITY: self._current(CONF_ELECTRICITY, DEFAULT_ELECTRICITY),
            CONF_GAS: self._current(CONF_GAS, DEFAULT_GAS),
        }
        return self.async_show_form(step_id="init", data_schema=vol.Schema(_prices_schema(defaults)), errors=errors)

    async def async_step_settings(self, user_input: dict | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(user_input)
            # Without electricity there is no transfer fee to ask for.
            transfer_mode = user_input.get(CONF_TRANSFER_MODE, TRANSFER_MODE_NONE)
            if transfer_mode == TRANSFER_MODE_FIXED:
                return await self.async_step_transfer_fixed()
            if transfer_mode == TRANSFER_MODE_DAY_NIGHT:
                return await self.async_step_transfer_day_night()
            return self.async_create_entry(title="", data=self._data)

        defaults = {
            CONF_VAT: self._current(CONF_VAT, DEFAULT_VAT),
            CONF_GAS_EXCISE: self._current(CONF_GAS_EXCISE, DEFAULT_GAS_EXCISE),
            CONF_TRANSFER_MODE: self._current(CONF_TRANSFER_MODE, DEFAULT_TRANSFER_MODE),
        }
        return self.async_show_form(
            step_id="settings",
            data_schema=_settings_schema(defaults, self._data[CONF_ELECTRICITY], self._data[CONF_GAS]),
        )

    async def async_step_transfer_fixed(self, user_input: dict | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(user_input)
            return self.async_create_entry(title="", data=self._data)
        defaults = {CONF_TRANSFER_FIXED: self._current(CONF_TRANSFER_FIXED, DEFAULT_TRANSFER_FIXED)}
        return self.async_show_form(step_id="transfer_fixed", data_schema=_fixed_schema(defaults))

    async def async_step_transfer_day_night(self, user_input: dict | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(user_input)
            return self.async_create_entry(title="", data=self._data)
        defaults = {
            CONF_TRANSFER_DAY: self._current(CONF_TRANSFER_DAY, DEFAULT_TRANSFER_DAY),
            CONF_TRANSFER_NIGHT: self._current(CONF_TRANSFER_NIGHT, DEFAULT_TRANSFER_NIGHT),
            CONF_TRANSFER_DAY_START: self._current(CONF_TRANSFER_DAY_START, DEFAULT_TRANSFER_DAY_START),
            CONF_TRANSFER_DAY_END: self._current(CONF_TRANSFER_DAY_END, DEFAULT_TRANSFER_DAY_END),
            CONF_TRANSFER_WEEKENDS_NIGHT: self._current(CONF_TRANSFER_WEEKENDS_NIGHT, DEFAULT_TRANSFER_WEEKENDS_NIGHT),
        }
        return self.async_show_form(step_id="transfer_day_night", data_schema=_day_night_schema(defaults))
