# Nordpool & EEX Spot Prices — Home Assistant Integration

Fetches electricity and gas spot prices and exposes them as Home Assistant sensor entities.

**Electricity** day-ahead prices come from the [Nord Pool data portal](https://data.nordpoolgroup.com/auction/day-ahead/prices) at 15-minute resolution, through [pynordpool](https://github.com/gjohansson-ST/pynordpool), the library Home Assistant's built-in Nord Pool integration uses.
**Gas** is fetched from the [EEX NGP daily CSV](https://www.eex.com/en/market-data/market-data-hub/natural-gas/indices) — the correct file is selected automatically based on the configured region.

Electricity sensors switch to the new price exactly at **:00, :15, :30 and :45** each hour, from prices already fetched. Gas prices are fetched within a minute after each of those times, because EEX updates them during the day. Electricity prices for a day are fetched from 12:00 CET the day before, when Nord Pool's day-ahead auction closes, until Nord Pool has published final prices for it, then reused; tomorrow's prices are usually published around 13:00 CET. Those fetches run 1–4 minutes before each quarter-hour, ahead of the many clients that ask Nord Pool on the hour.

## Supported regions

| Region | Electricity source | Gas source |
|---|---|---|
| Estonia (`ee`) | Nord Pool EE | EEX LVA-EST NGP |
| Latvia (`lv`) | Nord Pool LV | EEX LVA-EST NGP |
| Finland (`fi`) | Nord Pool FI | EEX FIN NGP |
| Lithuania (`lt`) | Nord Pool LT | EEX LTU NGP |

## Entities

Each configured integration entry creates up to three sensor entities: the two electricity sensors if electricity prices are switched on, and the gas sensor if gas prices are:

| Entity | State | Attributes |
|---|---|---|
| `Electricity Price 15min` | Current 15-min slot price (EUR/MWh) | `electricity_rows_today`, `electricity_rows_tomorrow`, `hourly_today`, `hourly_tomorrow`, `hourly_rows_today`, `hourly_rows_tomorrow`, `tomorrow_valid`, `updated_at` |
| `Electricity Price Hourly` | Hourly average of the four 15-min prices (EUR/MWh) | `hourly_today`, `hourly_tomorrow`, `hourly_rows_today`, `hourly_rows_tomorrow`, `tomorrow_valid`, `updated_at` |
| `Gas Price` | Today's gas price (EUR/MWh) | `gas_day`, `gas_tomorrow`, `gas_series`, `updated_at` |

All prices include VAT and any configured network transfer fees.

`tomorrow_valid` turns true once Nord Pool has published tomorrow's electricity prices, usually around 13:00 CET. Before that, `electricity_rows_tomorrow` already holds tomorrow's first hour, because local midnight in the Baltics and Finland falls at 23:00 CET on the previous day, inside a delivery day that is already published. `gas_tomorrow` is empty until EEX has a price for tomorrow's gas day.

The Gas Price sensor switches to the new gas day's price at local midnight. EEX lists a gas day at 0 until its first trade, which on a thin hub such as LVA-EST can come well after local midnight, especially after a weekend. Until then the sensor keeps showing yesterday's gas-day price. That gas day runs until 06:00 CET (07:00 in the Baltics and Finland), so its price is still the one in force overnight. `gas_day` names the gas day whose price is shown, as an ISO date. Older prices are never shown, so if a gas day never trades, the sensor reports unavailable from the next local midnight until the new gas day trades.

Hourly electricity prices come in two shapes. `hourly_today` and `hourly_tomorrow` map the hour number (0–23) to its price, which is convenient for looking up a given hour. `hourly_rows_today` and `hourly_rows_tomorrow` list `[epoch_seconds, price]` rows, one per clock hour at the start of that hour, which suits charts. On the days the clocks change, the row lists hold 23 or 25 rows. The hour-number maps have no entry for the skipped hour in spring, and in autumn their entry for the repeated hour is the average of both passes.

The Gas Price sensor's `gas_series` attribute lists `[epoch_seconds, price]` rows at local midnight today, tomorrow and the day after (tomorrow uses `gas_tomorrow`, or today's price until that is published), so step charts can draw gas across a fixed 48h window ending tomorrow 24:00.

## Installation

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=peetervalk&repository=HA-Nordpool-Gas&category=integration)

The button opens this repository in the Marketplace on Home Assistant 2026.11 and later, and in HACS on older versions.

### Marketplace (Home Assistant 2026.11 and later)

1. Go to **Settings → Marketplace** and select **Add from link** in the upper right
2. Under **GitHub link**, enter `peetervalk/HA-Nordpool-Gas` and select **Add**. Adding a repository from a link needs the Marketplace's GitHub connection
3. On the repository page select **Install**, check the version and select **Install** again
4. The setup wizard opens when the installation finishes. If you close it, go to **Settings → Devices & Services → Add Integration** and search for **Nordpool & EEX Spot Prices**

### HACS (Home Assistant 2026.5 to 2026.10)

1. In Home Assistant go to **HACS → Integrations → ⋮ → Custom repositories**
2. Add `https://github.com/peetervalk/HA-Nordpool-Gas` as category **Integration**
3. Search for **Nordpool & EEX Spot Prices** and install it
4. Restart Home Assistant
5. Go to **Settings → Devices & Services → Add Integration**, search for **Nordpool & EEX Spot Prices** and follow the setup wizard

### Manual

1. Copy `custom_components/ha_nordpool_gas/` into your HA `config/custom_components/` directory
2. Restart Home Assistant
3. Go to **Settings → Devices & Services → Add Integration**, search for **Nordpool & EEX Spot Prices**

## Configuration

Setup is done through UI.

### Setup wizard — step 1: Region and prices

| Field | Description | Default |
|---|---|---|
| Region | Price area — Estonia, Latvia, Finland or Lithuania | Estonia |
| Electricity prices (Nord Pool) | Create the two electricity sensors | On |
| Gas prices (EEX) | Create the gas sensor | On |

At least one of the two must be on. If you already get Nord Pool prices from Home Assistant's built-in [Nord Pool integration](https://www.home-assistant.io/integrations/nordpool/), switch electricity off and use this integration for gas only. Nord Pool is then never asked for prices.

### Setup wizard — step 2: Price settings

Only the fields for the prices switched on are shown.

| Field | Shown for | Description | Default |
|---|---|---|---|
| VAT (%) | Both | Applied to electricity and gas prices | 24.0 |
| Gas excise duty (EUR/MWh) | Gas | Fixed excise added to the raw gas price | 0.0 |
| Network transfer fee type | Electricity | How the electricity network tariff is included — see below | None |

Add all costs excluding VAT.

### Setup wizard — step 3: Transfer fees (conditional)

Selecting **None**, or switching electricity off, skips this step. The other two modes add a third page:

**Fixed rate** — one fee applied to all hours:

| Field | Description |
|---|---|
| Transfer fee (EUR/MWh) | Added to every electricity price slot |

**Day / Night rates** — two fees with configurable hours:

| Field | Description | Default |
|---|---|---|
| Day rate (EUR/MWh) | Applied during day hours on weekdays | 0.0 |
| Night rate (EUR/MWh) | Applied outside day hours and optionally weekends | 0.0 |
| Day starts at (hour 0–23) | First hour of the day tariff window | 7 |
| Day ends at (hour 0–23) | First hour after the day tariff window | 22 |
| Weekends always use night rate | Saturday and Sunday always billed at night rate | Yes |

> Example for a typical Estonian Elering tariff: day rate = your day tariff, night rate = your night tariff, day start = 7, day end = 22, weekends night = on.

### Reconfiguring after installation

Open **Settings → Devices & Services**, find the Nordpool & EEX Spot Prices entry and click **Configure** to switch electricity or gas prices on or off, or to update VAT, gas excise duty or transfer fee settings. HA will reload the integration automatically. Switching prices off removes their sensors; switching them back on recreates them with the same entity IDs, as long as no other entity has taken those IDs in the meantime.

> **Region cannot be changed after setup.** To switch region, remove the existing entry and add a new one. Multiple entries (one per region) are supported simultaneously.

## Actions

### `ha_nordpool_gas.refresh`

Forces an immediate fetch of gas prices, and of any electricity prices still missing, for all Nordpool & EEX Spot Prices instances that have those prices switched on, bypassing the normal schedule. Useful after a connectivity issue or for automations that need an up-to-date value on demand.

```yaml
action: ha_nordpool_gas.refresh
```

No parameters required.

## Using prices in automations

The `electricity_rows_today` and `hourly_today` attributes on the 15-min sensor contain full day arrays, which are useful for energy automations.

> **Gas Price availability:** the gas sensor reports unavailable if no fresh price has been received for more than one hour, or if neither today's nor yesterday's gas day has a price. This can happen on days when EEX publishes late or during connectivity issues. Electricity sensors remain available and keep using the prices already fetched for today and tomorrow — electricity prices are published once per day and do not change. If fetching keeps failing until those prices run out, the electricity sensors report `unknown` until the next successful fetch.
