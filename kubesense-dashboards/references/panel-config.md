# Panel `config` Reference

Source of truth: `webapp/src/pages/explorer/v2/utils/zod-schemas.ts` (`panelConfigSchema`).

**Every field has a `.catch()`, and so does the whole object.** `config: {}` is always
valid and inherits all defaults. A bad value never fails import — it silently reverts to
the default. Unknown keys are stripped.

## Full field list

| Field | Type / allowed values | Default |
|---|---|---|
| `lineWidth` | number 0–10 | `1.5` |
| `fillOpacity` | number 0–100 | `0` |
| `stackSeries` | boolean | `false` |
| `showTrend` | boolean | `false` |
| `showLabel` | boolean | `false` |
| `showPercentageChange` | boolean | `false` |
| `percentageChangeColorMode` | `standard` \| `invert` \| `same_as_value` | `standard` |
| `mergeTables` | `z.literal(true)` — always true, cannot be disabled | `true` |
| `legendVisibility` | boolean | `true` |
| `legendPlacement` | `bottom` \| `right` | `bottom` |
| `tooltipMode` | `single` \| `all` | `single` |
| `yAxisLabelFormatter` | one of the 221 units below, or `suffix:<text>` | `auto` |
| `yAxisMin` | number \| null | `null` |
| `yAxisMax` | number \| null | `null` |
| `yAxisIncludeZero` | boolean | `false` |
| `step` | `"auto"` \| **positive integer** | `auto` |
| `thresholds` | array, see below | one default entry |
| `thresholdDisplayMode` | see below | `off` |
| `valueOptions` | `{show, calculation}` | `{show:"calculate"}` |
| `colorScheme` | 5-variant union, see below | `{type:"palette",palette:"default"}` |
| `tableSettings` | `{columnWidths: Record<string, number>}` | `{columnWidths:{}}` |
| `alignColumns` | array, see below | `[]` |
| `columnFormatting` | array, see below | `[]` |
| `topListDisplayMode` | `flat` \| `stacked` | `flat` |
| `visualFormattingRules` | array, see below | `[]` |
| `timeFrame` | one of 15 keys, see below | absent — dashboard time |

`step` must be an *integer* — `60.5` silently becomes `"auto"`.

## `thresholdDisplayMode`

```
off | lines | lines_dashed | filled_regions | filled_regions_and_lines | filled_regions_and_lines_dashed
```

There is **no `enableThresholds` field** — it was removed. Use this instead.

## `thresholds[]`

```json
{ "threshold": 80, "color": "#e24d42", "isDefault": false, "isLabelShown": true, "label": "warn" }
```

| Field | Type | Default |
|---|---|---|
| `threshold` | number \| `"-Infinity"` \| `"Infinity"` | `"-Infinity"` |
| `color` | **any string** — hex expected | `"#56a64b"` |
| `isDefault` | boolean | — |
| `isLabelShown` | boolean, optional | — |
| `label` | string, optional | — |

The default `thresholds` value is **not** `[]` — it is one entry:

```json
[{ "threshold": "-Infinity", "color": "#56a64b", "isDefault": true, "isLabelShown": false, "label": "" }]
```

`color` is an unconstrained string, so named colors like `"green"` validate but will not
render as intended. The named constants in the codebase are hex: `#56a64b` (green),
`#ef843c` (orange), `#e24d42` (red).

## `colorScheme`

Discriminated on `type` — five variants:

```json
{ "type": "palette",    "palette": "default" }
{ "type": "single",     "color": "#e24d42" }
{ "type": "shades",     "color": "#e24d42" }
{ "type": "thresholds", "seriesReducer": "last" }
{ "type": "custom",     "colors": ["#e24d42", "#56a64b"] }
```

- `palette` — only `default`, `success`, `warning`, `error`. (`classic`, `warm`, `cool`,
  `vivid`, `muted` do **not** exist and silently fall back to `default`.)
- `seriesReducer` — `last` \| `min` \| `max`.
- `custom.colors` — at least one entry, each matching
  `/^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/`.

There is **no `colorPalette` field** — it was replaced by `colorScheme`.

On a **treemap**, colour is what tells one cell from its neighbour: every cell takes the
next entry of the resolved palette, the way a pie slice does. `single` therefore paints the
whole map one flat colour and is almost never what you want there — reach for `shades` if
you need the map in one hue.

## `fieldConfig.color` — per query

Not a `config` field: it lives on each **query** next to `fieldConfig.unit`, and applies to
every series that query yields. Precedence, highest first: threshold colour when
`colorScheme.type` is `thresholds` → the query's `fieldConfig.color` → threshold colour
otherwise (stat panels always carry a default base threshold) → the panel `colorScheme`.

```json
{ "type": "single",  "color": "#4AAD5A" }
{ "type": "palette", "palette": "error" }
{ "type": "palette", "palette": "warning", "offset": 2 }
```

- `single.color` — same hex pattern as `custom.colors`. One series takes the colour as
  is; a grouped query that returns several series is drawn in shades of it.
- `palette` — `default` | `success` | `warning` | `error`. Indexing restarts at 0 for the
  query rather than continuing the panel-wide series counter; `offset` (integer ≥ 0) rotates
  the palette so the first series takes that slot.
- Present on every query arm, including `formula`.

> [!NOTE]
> Ships with the query colour overrides release. A server that predates it strips the key
> (like any unknown field), so the query renders in the panel scheme rather than failing
> import.

## `valueOptions`

```json
{ "show": "calculate", "calculation": "last" }
```

`show` is the literal `"calculate"`. `calculation` is optional, with 10 values:

```
mean | standard_deviation | sum | max | min | median | last | first | range | min_above_zero
```

Leave `calculation` unset for an exact number over the whole range. Empty means "Whole range":
the webapp sends `aggregator: "total"` for ClickHouse-backed queries (RUM, logs, traces,
events, synthetics) and the server computes one aggregate over the whole time range, so a
unique count or percentile is right. Any `calculation` you set reduces the per-bucket values
instead. Metrics panels treat empty as `last`. `"total"` is not a valid value and fails
validation.

## `alignColumns[]`

```json
{
  "id": "col-1",
  "displayName": "",
  "mappings": [ { "queryLabel": "A", "field": "namespace", "is_attribute": false } ]
}
```

Used to align columns across queries in a table panel.

## `columnFormatting[]`

Per-column overrides for a **table** panel — display name, visibility, cell rendering, and
colouring. One entry per column you want to change; a column with no entry renders with its
default name and a plain numeric cell. Ignored by non-table panels.

```json
{
  "id": "b1e2…",
  "columnId": "count-a",
  "cellType": "number",
  "colorMode": "conditions",
  "conditions": [ { "operator": ">", "value": 100, "style": "red-background" } ],
  "range": { "palette": "green", "scale": "logarithmic", "min": null, "max": null },
  "displayName": "Requests",
  "hidden": false,
  "width": 120
}
```

| Field | Type / allowed values | Default |
|---|---|---|
| `id` | string — a uuid, the array key | required |
| `columnId` | string — the rendered column id this applies to | required |
| `cellType` | `number` \| `bar` | `number` |
| `colorMode` | `conditions` \| `range` | `conditions` |
| `conditions` | array of condition objects, see below | `[]` |
| `range` | object, see below | omitted |
| `displayName` | string | omitted |
| `hidden` | boolean | omitted |
| `width` | positive number (px) | omitted |

`columnId` is the id the renderer assigns, which differs by table shape: a merged dimension
column is its metric key (`service`, `@service`), a merged value column is the kebab-cased
query label (`a`, `count-a`), and an SPL/SQL column is `<name>-<index>`. A `columnId` matching
nothing currently rendered is **not** an error — the entry simply does not apply, which is
what lets a saved panel survive a query edit.

`displayName` is the outermost of the column-naming layers and wins over
`alignColumns[].displayName`, `columnFields[].alias`, and the field-catalog label. An empty or
whitespace-only value counts as absent (the derived name shows instead).

**`conditions[]`** — **last** match wins, in list order (not first, not most-specific).
A threshold list reads as escalating, so `> 10 green` above `> 15 red` paints 58 red; put
the most specific rule at the bottom:

| Field | Type | Notes |
|---|---|---|
| `operator` | `>` \| `>=` \| `<` \| `<=` \| `=` \| `!=` | required |
| `value` | number | required |
| `style` | see list below | `red-background` on a bad value |
| `color` | string (hex) | read only for `custom-background` / `custom-text` |

`style` values: `red-background`, `yellow-background`, `green-background`,
`light-red-background`, `light-yellow-background`, `light-green-background`, `red-text`,
`yellow-text`, `green-text`, `custom-background`, `custom-text`.

**`range`** — continuous colouring, read when `colorMode` is `range`:

| Field | Type | Default |
|---|---|---|
| `palette` | see list below | `green` |
| `scale` | `linear` \| `logarithmic` | `logarithmic` |
| `min` | number \| null (`null` = derive from data) | `null` |
| `max` | number \| null (`null` = derive from data) | `null` |

`palette` values: `green`, `orange`, `red`, `blue`, `red-green`, `red-blue`, `solid-green`,
`solid-orange`, `solid-red`, `solid-blue`, `solid-red-green`, `solid-red-blue`. Gradient
palettes go transparent→colour; two-hue ramps name their direction (`red-green` = red at the
minimum, green at the maximum).

> [!NOTE]
> **`bar`** cells are always coloured by `conditions` — the bar length carries the
> magnitude, so `range` applies to `number` cells only.
>
> `columnFormatting` ships with the panel field-overrides release. A server that predates it
> strips the key (like any unknown field), so the panel renders unformatted rather than
> failing import.

## `topListDisplayMode` and `visualFormattingRules[]`

Both are **top-list only**. Other panel types ignore them.

### `topListDisplayMode`

`flat` (default) draws one block per row. `stacked` splits each row's bar by the group-bys
**after the first**: the first group-by becomes the row, the rest become the blocks inside
it, with a legend underneath.

Stacking therefore needs **two or more `groupBy` entries** (or, for SPL/SQL panels, two or
more entries in the query's `list`). With one dimension the renderer falls back to `flat`
whatever this says — so `stacked` on a single-group-by panel is stale rather than broken,
and removing a group-by from a stacked panel cannot break it.

```json
{
  "panelType": "topList",
  "queries": [ { "selectedMode": "traces", "label": "A",
    "groupBy": [ {"field": "service", "type": "string", "is_attribute": false},
                 {"field": "status",  "type": "string", "is_attribute": false} ],
    "aggregation": {"function": "row_count"} } ],
  "config": { "topListDisplayMode": "stacked" }
}
```

### `visualFormattingRules[]`

Value-driven block colouring. **Supersedes `thresholds` on top-list panels** — the editor
no longer offers a Thresholds section there. Nothing rewrites `thresholds`, so a panel
saved with them keeps that colouring until its rule list is non-empty; the first rule takes
over.

```json
{ "id": "0c8f…", "operator": ">", "value": 1000, "style": "light-red-background" }
```

| Field | Type | Notes |
|---|---|---|
| `id` | string — a uuid, the array key | required |
| `operator` | `>` \| `>=` \| `<` \| `<=` \| `=` \| `!=` | required |
| `value` | number | required |
| `style` | see below | `light-red-background` on a bad value |
| `color` | string (hex) | read only for `custom-background` |

`style` values — **light backgrounds and custom only**, a narrower set than
`columnFormatting`'s conditions: `light-red-background`, `light-yellow-background`,
`light-green-background`, `custom-background`. A solid or `*-text` style is repaired to
`light-red-background`.

**Last** match wins, as with `columnFormatting[].conditions`.

Three behaviours worth knowing before writing rules:

- Every **block** is judged by its OWN value, not the row's. On a stacked row the rule marks
  the block that breached; on a flat row the single block is worth the row total, so the two
  agree.
- Once **any** rule exists, colour stops encoding the series and starts encoding the value:
  every block matching no rule collapses to one neutral colour, and the legend's swatches
  collapse with it. Remove every rule and the palette returns.
- `custom-background` with no `color` is **inert** — the rule paints nothing rather than
  failing import. The editor seeds a colour when you pick it; a hand-written preset has to
  supply one.

Colouring with no rules at all: a single group-by paints every row the same colour, and
multiple group-bys use the palette per series.

> [!NOTE]
> `topListDisplayMode` and `visualFormattingRules` ship with the top-list stacking release.
> A server that predates them strips the keys (like any unknown field), so the panel renders
> flat and unformatted rather than failing import.

## `timeFrame`

The panel's own time window. **Absent means the dashboard's time**, which is what almost
every panel wants. Set it only when the period is part of what the panel means: a
"Cost, month to date" stat beside hourly charts, or a "Deploys, previous week" count.

| Key | Window |
|---|---|
| `last_5m` `last_15m` `last_30m` `last_1h` `last_3h` `last_6h` `last_12h` `last_24h` `last_2d` `last_7d` `last_30d` | rolling, ending now |
| `week_to_date` | Monday 00:00 of this week → now |
| `month_to_date` | the 1st 00:00 of this month → now |
| `previous_week` | previous Monday 00:00 → Sunday 23:59:59.999 |
| `previous_month` | the 1st → the last day 23:59:59.999 of last month |

Weeks start on Monday. Calendar boundaries fall in the **viewer's** timezone, so two
viewers in different zones see different month-to-date figures. There are no absolute
ranges.

```json
{ "name": "Cost, month to date", "panelType": "stat", "queries": [ … ],
  "config": { "timeFrame": "month_to_date" } }
```

Every query the panel makes uses the window, the dashboard's time picker no longer moves
it, and drag-to-zoom is off on that panel. The panel shows a badge by its title.
Do not set it on `hostMap` or `slo` panels, or on an `alert` panel whose widget is not
`graph`: the webapp ignores it there and the panel follows the dashboard's time.
`validate-dashboard-json` refuses an unknown key: `last_90d`, `today` and `yesterday` do not
exist. `get-dashboard-details` reports the window as the panel's `time_frame`.
`run-dashboard-panel` always runs that panel over it, whether you name the panel by
`panel_id`, by name, or by address. When you re-run its queries by hand,
use that window, not the dashboard's range.

## `yAxisLabelFormatter` — all 221 values

Also the enum for `fieldConfig.unit` on any query. Any `suffix:<text>` is accepted as well,
see [Custom units](#custom-units).

> [!WARNING]
> `percent`, `percent_unit`, `short`, `bps`, `celsius`, `fahrenheit`, and `none` are
> **not** in this list. They silently become `auto`. Use `percentage`, `number`,
> `mCPU`/`CPU`, `bytes/sec` instead. `ops` **is** in the list now: operations per second.

**general** — `auto`, `number`, `raw`, `percentage`, `percentunit`, `per_sec`, `per_min`,
`per_hour`

**acceleration** — `meters_per_sec2`, `feet_per_sec2`, `g_unit`

**angle** — `degrees`, `radians`, `gradian`, `arc_minutes`, `arc_seconds`

**area** — `square_meters`, `square_feet`, `square_miles`, `acres`, `hectares`

**concentration** — `ppm`, `ppb`, `ng_m3`, `ng_Nm3`, `ug_m3`, `ug_Nm3`, `mg_m3`, `mg_Nm3`,
`g_m3`, `g_Nm3`, `mg_dL`, `mmol_L`

**currency** — `dollars`, `pounds`, `euro`, `yen`, `rubles`, `hryvnias`, `real`,
`danish_krone`, `icelandic_krona`, `norwegian_krone`, `swedish_krona`, `czech_koruna`,
`swiss_franc`, `polish_zloty`, `bitcoin`, `milli_bitcoin`, `micro_bitcoin`,
`south_african_rand`, `indian_rupee`, `south_korean_won`, `indonesian_rupiah`,
`philippine_peso`, `vietnamese_dong`, `turkish_lira`, `malaysian_ringgit`, `cfp_franc`,
`bulgarian_lev`, `guarani`, `inr`

**data** — `bytes`, `bytes_iec`, `bytes_si`, `bits_iec`, `bits_si`, `kibibytes`,
`kilobytes`, `mebibytes`, `megabytes`, `gibibytes`, `gigabytes`, `tebibytes`, `terabytes`,
`pebibytes`, `petabytes`

**data_rate** — `bytes/sec`, `gigabytes_per_hour`, `bytes_per_min`, `bytes_per_hour`,
`bits_per_min`, `bits_per_hour`, `packets_per_sec`, `bytes_per_sec_iec`,
`bytes_per_sec_si`, `bits_per_sec_iec`, `bits_per_sec_si`, `kibibytes_per_sec`,
`kibibits_per_sec`, `kilobytes_per_sec`, `kilobits_per_sec`, `mebibytes_per_sec`,
`mebibits_per_sec`, `megabytes_per_sec`, `megabits_per_sec`, `gibibytes_per_sec`,
`gibibits_per_sec`, `gigabytes_per_sec`, `gigabits_per_sec`, `tebibytes_per_sec`,
`tebibits_per_sec`, `terabytes_per_sec`, `terabits_per_sec`, `pebibytes_per_sec`,
`pebibits_per_sec`, `petabytes_per_sec`, `petabits_per_sec`

**throughput** — `reqps`, `reqpm`, `reqph`, `ops`, `opm`, `oph`, `eps`, `epm`, `eph`,
`mps`, `mpm`, `mph`

**cpu** — `mCPU`, `CPU`, `ecs_cpu_units`, `nanocores`

**energy** — `watt`, `kilowatt`, `megawatt`, `gigawatt`, `milliwatt`,
`watt_per_square_meter`, `volt_ampere`, `kilovolt_ampere`, `volt_ampere_reactive`,
`watt_hour`, `kilowatt_hour`, `kilowatt_min`, `megawatt_hour`, `ampere_hour`,
`kiloampere_hour`, `milliampere_hour`, `joule`, `electron_volt`, `ampere`, `kiloampere`,
`milliampere`, `volt`, `kilovolt`, `millivolt`, `decibel_milliwatt`, `milliohm`, `ohm`,
`kiloohm`, `megaohm`, `farad`, `microfarad`, `nanofarad`, `picofarad`, `femtofarad`,
`henry`, `millihenry`, `microhenry`, `lumens`

**flow** — `gallons_per_min`, `cubic_meters_per_sec`, `cubic_feet_per_sec`,
`cubic_feet_per_min`, `litre_per_hour`, `litre_per_min`, `millilitre_per_min`, `lux`

**force** — `newton_meters`, `kilonewton_meters`, `newtons`, `kilonewtons`

**hash_rate** — `hashes_per_sec`, `kilohashes_per_sec`, `megahashes_per_sec`,
`gigahashes_per_sec`, `terahashes_per_sec`, `petahashes_per_sec`, `exahashes_per_sec`

**mass** — `milligram`, `gram`, `pound`, `kilogram`, `metric_ton`

**length** — `millimeter`, `inch`, `feet`, `meter`, `kilometer`, `mile`

**pressure** — `millibars`, `bars`, `kilobars`, `pascals`, `hectopascals`, `kilopascals`,
`inches_of_mercury`, `psi`

**radiation** — `becquerel`, `curie`, `gray`, `rad`, `sievert`, `millisievert`,
`microsievert`, `rem`, `exposure`, `roentgen`, `sievert_per_hour`,
`millisievert_per_hour`, `microsievert_per_hour`

**time** — `nanoseconds`, `microseconds`, `milliseconds`, `seconds`, `minutes`, `hours`,
`days`, `ms_per_sec`

The `throughput` ids reuse Grafana's where Grafana has one (`reqps`, `ops`, `opm`, `eps`,
`epm`, `mps`, `mpm`), so a Grafana dashboard's unit carries over. They and the `per_*`
units scale K/M/B/T: `2.5K req/min`.

### Custom units

When no catalog unit fits, set `suffix:<text>`, Grafana's encoding:

```json
"yAxisLabelFormatter": "suffix:spans/min"
```

The text is drawn after the number and scales like a count: `2.72K spans/min`. A space
separates them unless the text starts with `/` or `%` (`suffix:/min` draws `12/min`).
`fieldConfig.unit` takes the same form. In `yAxisLabelFormatter`, blank text (`suffix:` or
`suffix:  `) is not a unit and silently becomes `auto`.

## Picking a unit

| Data | Unit |
|---|---|
| Trace `duration` aggregation | `nanoseconds` (auto-scales to µs/ms/s) |
| Ratio or error rate (already ×100) | `percentage` |
| Memory, disk, payload size | `bytes` |
| Byte throughput | `bytes/sec` |
| Request, operation, event or message rate | `reqps`/`reqpm`/`reqph`, `ops`/`opm`/`oph`, `eps`/`epm`/`eph`, `mps`/`mpm`/`mph` |
| A rate from `A * 60 / $__bucketDuration` | `per_min`, a `throughput` `*pm` id, or `suffix:<what>/min` |
| Anything the catalog lacks | `suffix:<text>` |
| CPU from `rate(container_cpu_usage_seconds_total[5m])` | `CPU`, or `mCPU` after ×1000 |
| Plain counts | `number` |
