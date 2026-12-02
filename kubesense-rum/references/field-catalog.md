# RUM Field Catalog

<!-- Source of truth: kubeapi/observability/fieldcatalog/rum_catalog.go. This file is
     edited by hand to match it; change both together. -->

The fields each RUM event type accepts in `query`, `group_by_fields`, `fields` and
`sort_by`. Type the **Field** column. Rules for reading the columns are in
[SKILL.md](../SKILL.md#rules); the short version:

- **LIKE**: `yes` means `LIKE` / `ILIKE` (wildcards and `~`) are accepted. `no` marks ids and
  other exact-match columns, so use `=` or `IN`. `-` means not a string.
- **Group**: `yes` means the field can be a `group_by_fields` entry. Array fields,
  free-search ids and text (except `error_message`, `fingerprint`, `issue_id`, `view_url`
  and `resource_url`, which group on a trimmed value), raw nanosecond durations and `_ms` / `_s` fields are `no`.
- **Platform**: `browser` or `mobile` means only that platform's SDK sends the field.
  Empty means every platform. Explorer queries do not enforce it: a field the
  application's SDK never sends is just empty.
- **boolean** fields take `true` or `false`.
- **Storage** is shown only where it differs from the field name. Type the field name;
  a storage name that differs is rejected.
- `_ms` / `_s` twins are filter-only in the list API: they are not list columns and not
  `sort_by` there. `search-rum` still accepts them as columns and `sort_by` and converts
  from the base field.
- Array fields (`list` in Notes) cannot be sorted: not as `sort_by`, in the list API or
  `search-rum`.
- Every field also accepts `feature_flag.<key>` and, with `is_attribute`, an `@key`
  attribute. See SKILL.md.

## `rum_session` (53 fields, plus 2 `_ms` / `_s` fields)

| Field | Type | LIKE | Group | Platform | Storage | Notes |
|---|---|---|---|---|---|---|
| `env` | string | yes | yes |  |  |  |
| `source` | string | yes | yes |  |  |  |
| `version` | string | yes | yes |  |  |  |
| `subtype` | string | yes | yes |  |  |  |
| `application_id` | string | yes | yes |  |  |  |
| `app_name` | string | yes | yes |  |  |  |
| `session_type` | string | yes | yes |  |  |  |
| `device_type` | string | yes | yes |  |  |  |
| `device_model` | string | yes | yes |  |  |  |
| `device_manufacturer` | string | yes | yes |  |  |  |
| `locale` | string | yes | yes |  |  |  |
| `timezone` | string | yes | yes |  |  |  |
| `os` | string | yes | yes |  |  |  |
| `os_version` | string | yes | yes |  |  |  |
| `browser_name` | string | yes | yes | browser |  |  |
| `browser_version` | string | yes | yes | browser |  |  |
| `network_connectivity_status` | string | yes | yes |  |  |  |
| `user_gender` | string | yes | yes |  |  |  |
| `country` | string | yes | yes |  |  |  |
| `scope_name` | string | yes | yes |  |  |  |
| `scope_version` | string | yes | yes |  |  |  |
| `build_version` | string | no | yes | mobile |  |  |
| `device_name` | string | yes | yes |  |  |  |
| `user_id` | string | no | yes |  |  |  |
| `user_name` | string | yes | yes |  |  |  |
| `user_email` | string | yes | yes |  |  |  |
| `user_mobile` | string | no | yes |  |  |  |
| `session_id` | string | no | no |  |  | free search |
| `session_has_replay` | boolean | - | yes |  |  |  |
| `session_is_active` | boolean | - | yes |  |  |  |
| `power_saving_mode` | boolean | - | yes | mobile |  |  |
| `battery_level` | number | - | yes | mobile |  |  |
| `brightness_level` | number | - | yes | mobile |  |  |
| `user_age` | number | - | yes |  |  |  |
| `service` | string | yes | no |  | `services` | list; filter only (`=` is membership) |
| `state` | string | yes | no |  | `states` | list; filter only (`=` is membership) |
| `city` | string | yes | no |  | `cities` | list; filter only (`=` is membership) |
| `network_connectivity` | string | yes | no |  | `network_connectivity_list` | list; filter only (`=` is membership) |
| `ip` | string | no | no |  | `ip_list` | list; filter only (`=` is membership) |
| `first_view_name` | string | yes | yes |  |  |  |
| `last_view_name` | string | yes | yes |  |  |  |
| `session_referrer` | string | yes | no | browser |  | free search |
| `sampled_for_replay` | boolean | - | yes |  |  |  |
| `time_spent` | number | - | no |  |  | nanoseconds; use `time_spent_ms` / `_s` to filter |
| `view_count` | number | - | yes |  |  |  |
| `action_count` | number | - | yes |  |  |  |
| `error_count` | number | - | yes |  |  |  |
| `crash_count` | number | - | yes | mobile |  |  |
| `resource_count` | number | - | yes |  |  |  |
| `long_task_count` | number | - | yes |  |  |  |
| `frozen_frame_count` | number | - | yes | mobile |  |  |
| `slow_rendered_count` | number | - | yes | mobile |  |  |
| `frustration_count` | number | - | yes |  |  |  |

Duration variants: `<name>_ms` and `<name>_s` (number; filter-only, never aggregated or grouped) for `time_spent`.

Not filterable or groupable: `start_timestamp`, `end_timestamp`, `tags`.

## `rum_view` (86 fields, plus 32 `_ms` / `_s` fields)

| Field | Type | LIKE | Group | Platform | Storage | Notes |
|---|---|---|---|---|---|---|
| `env` | string | yes | yes |  |  |  |
| `source` | string | yes | yes |  |  |  |
| `version` | string | yes | yes |  |  |  |
| `subtype` | string | yes | yes |  |  |  |
| `application_id` | string | yes | yes |  |  |  |
| `app_name` | string | yes | yes |  |  |  |
| `session_type` | string | yes | yes |  |  |  |
| `device_type` | string | yes | yes |  |  |  |
| `device_model` | string | yes | yes |  |  |  |
| `device_manufacturer` | string | yes | yes |  |  |  |
| `locale` | string | yes | yes |  |  |  |
| `timezone` | string | yes | yes |  |  |  |
| `os` | string | yes | yes |  |  |  |
| `os_version` | string | yes | yes |  |  |  |
| `browser_name` | string | yes | yes | browser |  |  |
| `browser_version` | string | yes | yes | browser |  |  |
| `network_connectivity_status` | string | yes | yes |  |  |  |
| `user_gender` | string | yes | yes |  |  |  |
| `country` | string | yes | yes |  |  |  |
| `scope_name` | string | yes | yes |  |  |  |
| `scope_version` | string | yes | yes |  |  |  |
| `build_version` | string | no | yes | mobile |  |  |
| `device_name` | string | yes | yes |  |  |  |
| `user_id` | string | no | yes |  |  |  |
| `user_name` | string | yes | yes |  |  |  |
| `user_email` | string | yes | yes |  |  |  |
| `user_mobile` | string | no | yes |  |  |  |
| `session_id` | string | no | no |  |  | free search |
| `session_has_replay` | boolean | - | yes |  |  |  |
| `session_is_active` | boolean | - | yes |  |  |  |
| `power_saving_mode` | boolean | - | yes | mobile |  |  |
| `battery_level` | number | - | yes | mobile |  |  |
| `brightness_level` | number | - | yes | mobile |  |  |
| `user_age` | number | - | yes |  |  |  |
| `service` | string | yes | yes |  |  |  |
| `network_connectivity` | string | yes | yes |  |  |  |
| `network_effective_type` | string | yes | yes | browser |  |  |
| `state` | string | yes | yes |  |  |  |
| `city` | string | yes | yes |  |  |  |
| `geo_source` | string | yes | yes |  |  |  |
| `cellular` | string | no | yes | mobile |  |  |
| `ip` | string | no | no |  |  | list; filter only (`=` is membership) |
| `view_id` | string | no | no |  |  | free search |
| `view_url` | string | yes | yes |  |  | free search; group label is the path without query string |
| `view_name` | string | yes | yes |  |  |  |
| `loading_type` | string | yes | yes |  |  |  |
| `lcp_target_selector` | string | no | no | browser |  | free search |
| `fi_target_selector` | string | no | no | browser |  | free search |
| `inp_target_selector` | string | no | no | browser |  | free search |
| `cls_target_selector` | string | no | no | browser |  | free search |
| `view_referrer` | string | yes | no | browser |  | free search |
| `sampled_for_replay` | boolean | - | yes |  |  |  |
| `view_is_active` | boolean | - | yes |  |  |  |
| `slow_rendered` | boolean | - | yes | mobile |  |  |
| `view_time_spent` | number | - | no |  |  | nanoseconds; use `view_time_spent_ms` / `_s` to filter |
| `network_settled_time` | number | - | no | mobile |  | nanoseconds; use `network_settled_time_ms` / `_s` to filter |
| `interaction_to_next_view_time` | number | - | no | mobile |  | nanoseconds; use `interaction_to_next_view_time_ms` / `_s` to filter |
| `loading_time` | number | - | no |  |  | nanoseconds; use `loading_time_ms` / `_s` to filter |
| `action_count` | number | - | yes |  |  |  |
| `error_count` | number | - | yes |  |  |  |
| `crash_count` | number | - | yes | mobile |  |  |
| `long_task_count` | number | - | yes |  |  |  |
| `frozen_frame_count` | number | - | yes | mobile |  |  |
| `resource_count` | number | - | yes |  |  |  |
| `frustration_count` | number | - | yes |  |  |  |
| `memory_average` | number | - | yes | mobile |  |  |
| `memory_max` | number | - | yes | mobile |  |  |
| `cpu_ticks_count` | number | - | yes | mobile |  |  |
| `cpu_ticks_per_second` | number | - | yes | mobile |  |  |
| `refresh_rate_average` | number | - | yes | mobile |  |  |
| `refresh_rate_min` | number | - | yes | mobile |  |  |
| `slow_frames_rate` | number | - | yes | mobile |  |  |
| `freeze_rate` | number | - | yes | mobile |  |  |
| `fcp` | number | - | no | browser |  | nanoseconds; use `fcp_ms` / `_s` to filter |
| `lcp` | number | - | no | browser |  | nanoseconds; use `lcp_ms` / `_s` to filter |
| `fid` | number | - | no | browser |  | nanoseconds; use `fid_ms` / `_s` to filter |
| `fit` | number | - | no | browser |  | nanoseconds; use `fit_ms` / `_s` to filter |
| `inp` | number | - | no | browser |  | nanoseconds; use `inp_ms` / `_s` to filter |
| `inp_time` | number | - | no | browser |  | nanoseconds; use `inp_time_ms` / `_s` to filter |
| `cls` | number | - | yes | browser |  |  |
| `cls_time` | number | - | no | browser |  | nanoseconds; use `cls_time_ms` / `_s` to filter |
| `dom_complete` | number | - | no | browser |  | nanoseconds; use `dom_complete_ms` / `_s` to filter |
| `dom_content_loaded` | number | - | no | browser |  | nanoseconds; use `dom_content_loaded_ms` / `_s` to filter |
| `dom_interactive` | number | - | no | browser |  | nanoseconds; use `dom_interactive_ms` / `_s` to filter |
| `load_event` | number | - | no | browser |  | nanoseconds; use `load_event_ms` / `_s` to filter |
| `first_byte` | number | - | no | browser |  | nanoseconds; use `first_byte_ms` / `_s` to filter |

Duration variants: `<name>_ms` and `<name>_s` (number; filter-only, never aggregated or grouped) for `view_time_spent`, `network_settled_time`, `interaction_to_next_view_time`, `loading_time`, `fcp`, `lcp`, `fid`, `fit`, `inp`, `inp_time`, `cls_time`, `dom_complete`, `dom_content_loaded`, `dom_interactive`, `load_event`, `first_byte`.

Not filterable or groupable: `start_timestamp`, `end_timestamp`, `tags`, `longitude`, `latitude`, `display`.

## `rum_action` (58 fields, plus 2 `_ms` / `_s` fields)

| Field | Type | LIKE | Group | Platform | Storage | Notes |
|---|---|---|---|---|---|---|
| `env` | string | yes | yes |  |  |  |
| `source` | string | yes | yes |  |  |  |
| `version` | string | yes | yes |  |  |  |
| `subtype` | string | yes | yes |  |  |  |
| `application_id` | string | yes | yes |  |  |  |
| `app_name` | string | yes | yes |  |  |  |
| `session_type` | string | yes | yes |  |  |  |
| `device_type` | string | yes | yes |  |  |  |
| `device_model` | string | yes | yes |  |  |  |
| `device_manufacturer` | string | yes | yes |  |  |  |
| `locale` | string | yes | yes |  |  |  |
| `timezone` | string | yes | yes |  |  |  |
| `os` | string | yes | yes |  |  |  |
| `os_version` | string | yes | yes |  |  |  |
| `browser_name` | string | yes | yes | browser |  |  |
| `browser_version` | string | yes | yes | browser |  |  |
| `network_connectivity_status` | string | yes | yes |  |  |  |
| `user_gender` | string | yes | yes |  |  |  |
| `country` | string | yes | yes |  |  |  |
| `scope_name` | string | yes | yes |  |  |  |
| `scope_version` | string | yes | yes |  |  |  |
| `build_version` | string | no | yes | mobile |  |  |
| `device_name` | string | yes | yes |  |  |  |
| `user_id` | string | no | yes |  |  |  |
| `user_name` | string | yes | yes |  |  |  |
| `user_email` | string | yes | yes |  |  |  |
| `user_mobile` | string | no | yes |  |  |  |
| `session_id` | string | no | no |  |  | free search |
| `session_has_replay` | boolean | - | yes |  |  |  |
| `session_is_active` | boolean | - | yes |  |  |  |
| `power_saving_mode` | boolean | - | yes | mobile |  |  |
| `battery_level` | number | - | yes | mobile |  |  |
| `brightness_level` | number | - | yes | mobile |  |  |
| `user_age` | number | - | yes |  |  |  |
| `service` | string | yes | yes |  |  |  |
| `network_connectivity` | string | yes | yes |  |  |  |
| `network_effective_type` | string | yes | yes | browser |  |  |
| `state` | string | yes | yes |  |  |  |
| `city` | string | yes | yes |  |  |  |
| `geo_source` | string | yes | yes |  |  |  |
| `cellular` | string | no | yes | mobile |  |  |
| `ip` | string | no | yes |  |  |  |
| `view_id` | string | no | no |  |  | free search |
| `view_url` | string | yes | yes |  |  | free search; group label is the path without query string |
| `view_name` | string | yes | yes |  |  |  |
| `action_type` | string | yes | yes |  |  |  |
| `action_name` | string | yes | yes |  |  |  |
| `action_target` | string | yes | yes |  |  |  |
| `frustration_type` | string | yes | yes |  |  |  |
| `action_name_source` | string | yes | yes |  |  |  |
| `action_id` | string | no | no |  |  | free search |
| `action_target_selector` | string | no | no | browser |  | free search |
| `view_in_foreground` | boolean | - | yes | mobile |  |  |
| `loading_time` | number | - | no |  |  | nanoseconds; use `loading_time_ms` / `_s` to filter |
| `error_count` | number | - | yes |  |  |  |
| `crash_count` | number | - | yes | mobile |  |  |
| `long_task_count` | number | - | yes |  |  |  |
| `resource_count` | number | - | yes |  |  |  |

Duration variants: `<name>_ms` and `<name>_s` (number; filter-only, never aggregated or grouped) for `loading_time`.

Not filterable or groupable: `start_timestamp`, `end_timestamp`, `tags`, `longitude`, `latitude`.

## `rum_error` (70 fields, plus 4 `_ms` / `_s` fields)

| Field | Type | LIKE | Group | Platform | Storage | Notes |
|---|---|---|---|---|---|---|
| `env` | string | yes | yes |  |  |  |
| `source` | string | yes | yes |  |  |  |
| `version` | string | yes | yes |  |  |  |
| `subtype` | string | yes | yes |  |  |  |
| `application_id` | string | yes | yes |  |  |  |
| `app_name` | string | yes | yes |  |  |  |
| `session_type` | string | yes | yes |  |  |  |
| `device_type` | string | yes | yes |  |  |  |
| `device_model` | string | yes | yes |  |  |  |
| `device_manufacturer` | string | yes | yes |  |  |  |
| `locale` | string | yes | yes |  |  |  |
| `timezone` | string | yes | yes |  |  |  |
| `os` | string | yes | yes |  |  |  |
| `os_version` | string | yes | yes |  |  |  |
| `browser_name` | string | yes | yes | browser |  |  |
| `browser_version` | string | yes | yes | browser |  |  |
| `network_connectivity_status` | string | yes | yes |  |  |  |
| `user_gender` | string | yes | yes |  |  |  |
| `country` | string | yes | yes |  |  |  |
| `scope_name` | string | yes | yes |  |  |  |
| `scope_version` | string | yes | yes |  |  |  |
| `build_version` | string | no | yes | mobile |  |  |
| `device_name` | string | yes | yes |  |  |  |
| `user_id` | string | no | yes |  |  |  |
| `user_name` | string | yes | yes |  |  |  |
| `user_email` | string | yes | yes |  |  |  |
| `user_mobile` | string | no | yes |  |  |  |
| `session_id` | string | no | no |  |  | free search |
| `session_has_replay` | boolean | - | yes |  |  |  |
| `session_is_active` | boolean | - | yes |  |  |  |
| `power_saving_mode` | boolean | - | yes | mobile |  |  |
| `battery_level` | number | - | yes | mobile |  |  |
| `brightness_level` | number | - | yes | mobile |  |  |
| `user_age` | number | - | yes |  |  |  |
| `service` | string | yes | yes |  |  |  |
| `network_connectivity` | string | yes | yes |  |  |  |
| `network_effective_type` | string | yes | yes | browser |  |  |
| `state` | string | yes | yes |  |  |  |
| `city` | string | yes | yes |  |  |  |
| `geo_source` | string | yes | yes |  |  |  |
| `cellular` | string | no | yes | mobile |  |  |
| `ip` | string | no | yes |  |  |  |
| `view_id` | string | no | no |  |  | free search |
| `view_url` | string | yes | yes |  |  | free search; group label is the path without query string |
| `view_name` | string | yes | yes |  |  |  |
| `action_id` | string | no | no |  | `actions_id` | list; filter only (`=` is membership); free search |
| `resource_method` | string | yes | yes |  |  |  |
| `protocol` | string | yes | yes |  |  |  |
| `clustered_resource` | string | no | yes |  |  |  |
| `resource_host` | string | yes | yes |  |  |  |
| `provider_type` | string | no | yes |  |  |  |
| `resource_url` | string | yes | yes |  |  | free search; group label is the path without query string |
| `resource_path` | string | yes | no |  |  | free search |
| `status_code` | number | - | yes |  |  |  |
| `duration` | number | - | no |  |  | nanoseconds; use `duration_ms` / `_s` to filter |
| `error_type` | string | yes | yes |  |  |  |
| `error_category` | string | yes | yes |  |  |  |
| `error_source` | string | yes | yes |  |  |  |
| `source_type` | string | yes | yes |  |  |  |
| `status` | string | yes | yes |  |  |  |
| `error_id` | string | no | no |  |  | free search |
| `error_message` | string | yes | yes |  |  | free search; group label is the first 200 characters |
| `fingerprint` | string | no | yes |  |  | free search; groupable |
| `handling` | string | no | yes |  |  |  |
| `is_crash` | boolean | - | yes | mobile |  |  |
| `issue_id` | string | no | yes |  |  | free search; groupable |
| `severity` | string | no | yes |  | `is_crash` | values: `crash` `error` |
| `view_in_foreground` | boolean | - | yes | mobile |  |  |
| `was_truncated` | boolean | - | yes |  |  |  |
| `time_since_app_start` | number | - | no | mobile |  | nanoseconds; use `time_since_app_start_ms` / `_s` to filter |

Duration variants: `<name>_ms` and `<name>_s` (number; filter-only, never aggregated or grouped) for `duration`, `time_since_app_start`.

Not filterable or groupable: `start_timestamp`, `end_timestamp`, `tags`, `longitude`, `latitude`, `error_stack`, `handling_stack`, `threads`.

## `rum_resource` (80 fields, plus 30 `_ms` / `_s` fields)

| Field | Type | LIKE | Group | Platform | Storage | Notes |
|---|---|---|---|---|---|---|
| `env` | string | yes | yes |  |  |  |
| `source` | string | yes | yes |  |  |  |
| `version` | string | yes | yes |  |  |  |
| `subtype` | string | yes | yes |  |  |  |
| `application_id` | string | yes | yes |  |  |  |
| `app_name` | string | yes | yes |  |  |  |
| `session_type` | string | yes | yes |  |  |  |
| `device_type` | string | yes | yes |  |  |  |
| `device_model` | string | yes | yes |  |  |  |
| `device_manufacturer` | string | yes | yes |  |  |  |
| `locale` | string | yes | yes |  |  |  |
| `timezone` | string | yes | yes |  |  |  |
| `os` | string | yes | yes |  |  |  |
| `os_version` | string | yes | yes |  |  |  |
| `browser_name` | string | yes | yes | browser |  |  |
| `browser_version` | string | yes | yes | browser |  |  |
| `network_connectivity_status` | string | yes | yes |  |  |  |
| `user_gender` | string | yes | yes |  |  |  |
| `country` | string | yes | yes |  |  |  |
| `scope_name` | string | yes | yes |  |  |  |
| `scope_version` | string | yes | yes |  |  |  |
| `build_version` | string | no | yes | mobile |  |  |
| `device_name` | string | yes | yes |  |  |  |
| `user_id` | string | no | yes |  |  |  |
| `user_name` | string | yes | yes |  |  |  |
| `user_email` | string | yes | yes |  |  |  |
| `user_mobile` | string | no | yes |  |  |  |
| `session_id` | string | no | no |  |  | free search |
| `session_has_replay` | boolean | - | yes |  |  |  |
| `session_is_active` | boolean | - | yes |  |  |  |
| `power_saving_mode` | boolean | - | yes | mobile |  |  |
| `battery_level` | number | - | yes | mobile |  |  |
| `brightness_level` | number | - | yes | mobile |  |  |
| `user_age` | number | - | yes |  |  |  |
| `service` | string | yes | yes |  |  |  |
| `network_connectivity` | string | yes | yes |  |  |  |
| `network_effective_type` | string | yes | yes | browser |  |  |
| `state` | string | yes | yes |  |  |  |
| `city` | string | yes | yes |  |  |  |
| `geo_source` | string | yes | yes |  |  |  |
| `cellular` | string | no | yes | mobile |  |  |
| `ip` | string | no | yes |  |  |  |
| `view_id` | string | no | no |  |  | free search |
| `view_url` | string | yes | yes |  |  | free search; group label is the path without query string |
| `view_name` | string | yes | yes |  |  |  |
| `action_id` | string | no | no |  | `actions_id` | list; filter only (`=` is membership); free search |
| `resource_method` | string | yes | yes |  |  |  |
| `protocol` | string | yes | yes |  |  |  |
| `clustered_resource` | string | no | yes |  |  |  |
| `resource_host` | string | yes | yes |  |  |  |
| `provider_type` | string | no | yes |  |  |  |
| `resource_url` | string | yes | yes |  |  | free search; group label is the path without query string |
| `resource_path` | string | yes | no |  |  | free search |
| `status_code` | number | - | yes |  |  |  |
| `duration` | number | - | no |  |  | nanoseconds; use `duration_ms` / `_s` to filter |
| `resource_type` | string | yes | yes |  |  |  |
| `render_blocking_status` | string | yes | yes | browser |  |  |
| `delivery_type` | string | yes | yes | browser |  |  |
| `resource_id` | string | no | no |  |  | free search |
| `trace_id` | string | no | no |  |  | free search |
| `span_id` | string | no | no |  |  | free search |
| `parent_span_id` | string | no | no |  |  | free search |
| `response_size` | number | - | yes |  |  |  |
| `encoded_body_size` | number | - | yes |  |  |  |
| `decoded_body_size` | number | - | yes |  |  |  |
| `transfer_size` | number | - | yes |  |  |  |
| `worker_start` | number | - | no | browser |  | nanoseconds; use `worker_start_ms` / `_s` to filter |
| `worker_duration` | number | - | no | browser |  | nanoseconds; use `worker_duration_ms` / `_s` to filter |
| `dns_start` | number | - | no |  |  | nanoseconds; use `dns_start_ms` / `_s` to filter |
| `dns_duration` | number | - | no |  |  | nanoseconds; use `dns_duration_ms` / `_s` to filter |
| `connect_start` | number | - | no |  |  | nanoseconds; use `connect_start_ms` / `_s` to filter |
| `connect_duration` | number | - | no |  |  | nanoseconds; use `connect_duration_ms` / `_s` to filter |
| `ssl_start` | number | - | no |  |  | nanoseconds; use `ssl_start_ms` / `_s` to filter |
| `ssl_duration` | number | - | no |  |  | nanoseconds; use `ssl_duration_ms` / `_s` to filter |
| `first_byte_start` | number | - | no |  |  | nanoseconds; use `first_byte_start_ms` / `_s` to filter |
| `first_byte_duration` | number | - | no |  |  | nanoseconds; use `first_byte_duration_ms` / `_s` to filter |
| `download_start` | number | - | no |  |  | nanoseconds; use `download_start_ms` / `_s` to filter |
| `download_duration` | number | - | no |  |  | nanoseconds; use `download_duration_ms` / `_s` to filter |
| `redirect_start` | number | - | no | browser |  | nanoseconds; use `redirect_start_ms` / `_s` to filter |
| `redirect_duration` | number | - | no | browser |  | nanoseconds; use `redirect_duration_ms` / `_s` to filter |

Duration variants: `<name>_ms` and `<name>_s` (number; filter-only, never aggregated or grouped) for `duration`, `worker_start`, `worker_duration`, `dns_start`, `dns_duration`, `connect_start`, `connect_duration`, `ssl_start`, `ssl_duration`, `first_byte_start`, `first_byte_duration`, `download_start`, `download_duration`, `redirect_start`, `redirect_duration`.

Not filterable or groupable: `start_timestamp`, `end_timestamp`, `tags`, `longitude`, `latitude`, `graphql`.

## `rum_long_task` (54 fields, plus 8 `_ms` / `_s` fields)

| Field | Type | LIKE | Group | Platform | Storage | Notes |
|---|---|---|---|---|---|---|
| `env` | string | yes | yes |  |  |  |
| `source` | string | yes | yes |  |  |  |
| `version` | string | yes | yes |  |  |  |
| `subtype` | string | yes | yes |  |  |  |
| `application_id` | string | yes | yes |  |  |  |
| `app_name` | string | yes | yes |  |  |  |
| `session_type` | string | yes | yes |  |  |  |
| `device_type` | string | yes | yes |  |  |  |
| `device_model` | string | yes | yes |  |  |  |
| `device_manufacturer` | string | yes | yes |  |  |  |
| `locale` | string | yes | yes |  |  |  |
| `timezone` | string | yes | yes |  |  |  |
| `os` | string | yes | yes |  |  |  |
| `os_version` | string | yes | yes |  |  |  |
| `browser_name` | string | yes | yes | browser |  |  |
| `browser_version` | string | yes | yes | browser |  |  |
| `network_connectivity_status` | string | yes | yes |  |  |  |
| `user_gender` | string | yes | yes |  |  |  |
| `country` | string | yes | yes |  |  |  |
| `scope_name` | string | yes | yes |  |  |  |
| `scope_version` | string | yes | yes |  |  |  |
| `build_version` | string | no | yes | mobile |  |  |
| `device_name` | string | yes | yes |  |  |  |
| `user_id` | string | no | yes |  |  |  |
| `user_name` | string | yes | yes |  |  |  |
| `user_email` | string | yes | yes |  |  |  |
| `user_mobile` | string | no | yes |  |  |  |
| `session_id` | string | no | no |  |  | free search |
| `session_has_replay` | boolean | - | yes |  |  |  |
| `session_is_active` | boolean | - | yes |  |  |  |
| `power_saving_mode` | boolean | - | yes | mobile |  |  |
| `battery_level` | number | - | yes | mobile |  |  |
| `brightness_level` | number | - | yes | mobile |  |  |
| `user_age` | number | - | yes |  |  |  |
| `service` | string | yes | yes |  |  |  |
| `network_connectivity` | string | yes | yes |  |  |  |
| `network_effective_type` | string | yes | yes | browser |  |  |
| `state` | string | yes | yes |  |  |  |
| `city` | string | yes | yes |  |  |  |
| `geo_source` | string | yes | yes |  |  |  |
| `cellular` | string | no | yes | mobile |  |  |
| `ip` | string | no | yes |  |  |  |
| `view_id` | string | no | no |  |  | free search |
| `view_url` | string | yes | yes |  |  | free search; group label is the path without query string |
| `view_name` | string | yes | yes |  |  |  |
| `action_id` | string | no | no |  | `actions_id` | list; filter only (`=` is membership); free search |
| `duration` | number | - | no |  |  | nanoseconds; use `duration_ms` / `_s` to filter |
| `long_task_name` | string | yes | yes | browser |  |  |
| `entry_type` | string | no | yes | browser |  |  |
| `long_task_id` | string | no | no |  |  | free search |
| `is_frozen_frame` | boolean | - | yes | mobile |  |  |
| `blocking_duration` | number | - | no | browser |  | nanoseconds; use `blocking_duration_ms` / `_s` to filter |
| `render_start` | number | - | no | browser |  | nanoseconds; use `render_start_ms` / `_s` to filter |
| `style_and_layout_start` | number | - | no | browser |  | nanoseconds; use `style_and_layout_start_ms` / `_s` to filter |

Duration variants: `<name>_ms` and `<name>_s` (number; filter-only, never aggregated or grouped) for `duration`, `blocking_duration`, `render_start`, `style_and_layout_start`.

Not filterable or groupable: `start_timestamp`, `end_timestamp`, `tags`, `longitude`, `latitude`, `first_ui_event_timestamp`.
