# ISI sample: home-assistant/core

- Repo: home-assistant/core
- Clone URL: https://github.com/home-assistant/core.git
- Pinned SHA: 57c3b9fc31a609ae1d4028f412b127fd492d6e49
- Clone date: 2026-07-17
- Sample design: protocol step 9, two-stage. Stage 1: module pair drawn without
  replacement with probability proportional to its cross-integration import-site
  count (grimp import details, named->named edges only). Stage 2: one uniform
  random site within the drawn pair. Seed 20260718 (recorded in commands.sh).
  Sites are non-test by construction (graph covers the `homeassistant/` package
  only; `tests/**` is outside the graph scope).
- Frame: 4,484 named->named module edges, 20 pairs drawn
  (data/raw/home-assistant/isi_candidates.json).
- Classification: Khononov four levels. Decision rule for this ecosystem
  (logged before classification): **contract** = site consumes the target's
  published extension surface as definitions (entity base classes and
  EntityDescription subclassing, platform constants/enums, ABC/protocol types,
  registration decorators or typed registration handles of documented extension
  APIs); **model** = site consumes the target's data/attribute schema beyond a
  published interface definition; **functional** = site invokes the target's
  runtime behavior (function call executing the other integration's logic);
  **intrusive** = underscore-private or internal symbols. First pass by the
  evaluator agent; all 20 sites inspected in source context (verified_share
  1.0); researcher spot-verification per playbook §4 happens at FINDINGS time.

## Result

ISI = contract / total = **17/20 = 0.85** (contract 17, model 1, functional 2,
intrusive 0).

## Sites

1. **system_health -> websocket_api** — `homeassistant/components/system_health/__init__.py:13`
   `from homeassistant.components import websocket_api`
   Used as `websocket_api.async_register_command(...)`, `@websocket_api.websocket_command(...)`,
   `websocket_api.ActiveConnection` type, `websocket_api.messages.event_message(...)`.
   Registration into the documented websocket command extension API. **contract**
2. **rapt_ble -> bluetooth** — `homeassistant/components/rapt_ble/config_flow.py:8`
   `from homeassistant.components import bluetooth`
   Used as `await bluetooth.async_request_active_scan(self.hass)`: invokes the
   bluetooth integration's runtime scanning behavior. **functional**
3. **rtorrent -> sensor** — `homeassistant/components/rtorrent/sensor.py:9`
   imports `PLATFORM_SCHEMA, SensorDeviceClass, SensorEntity, SensorEntityDescription`.
   Entity-platform base classes/constants for subclassing. **contract**
4. **cloud -> http** — `homeassistant/components/cloud/http_api.py:31`
   imports `KEY_HASS, HomeAssistantView, require_admin`: view base class and
   decorator of the documented HTTP view extension API. **contract**
5. **zha -> update** — `homeassistant/components/zha/update.py:10`
   imports `UpdateDeviceClass, UpdateEntity, UpdateEntityFeature`. **contract**
6. **zone -> device_tracker** — `homeassistant/components/zone/__init__.py:536`
   imports `ATTR_IN_ZONES` and reads `state.attributes[ATTR_IN_ZONES]` of
   device_tracker-owned states: the coupling is knowledge of device_tracker's
   state-attribute schema, i.e., its data model, beyond an interface
   definition. **model**
7. **screenlogic -> light** — `homeassistant/components/screenlogic/light.py:9`
   imports `ColorMode, LightEntity, LightEntityDescription`. **contract**
8. **openai_conversation -> tts** — `homeassistant/components/openai_conversation/tts.py:10`
   imports `ATTR_PREFERRED_FORMAT, ATTR_VOICE, TextToSpeechEntity, TtsAudioType, Voice`. **contract**
9. **airobot -> climate** — `homeassistant/components/airobot/climate.py:14`
   imports `PRESET_*, ClimateEntity, ClimateEntityFeature, HVACAction, HVACMode`. **contract**
10. **airzone_cloud -> diagnostics** — `homeassistant/components/airzone_cloud/diagnostics.py:22`
    `from homeassistant.components.diagnostics import async_redact_data`; called at
    line 132: executes the diagnostics integration's redaction logic. **functional**
11. **conversation -> http** — `homeassistant/components/conversation/http.py:9`
    imports `http` package (plus `http.data_validator.RequestDataValidator` at line 10);
    registers `ConversationProcessView` via `hass.http.register_view`: documented
    view registration interface. **contract**
12. **smhi -> weather** — `homeassistant/components/smhi/weather.py:8`
    imports `ATTR_CONDITION_* constants, WeatherEntity, ...`. **contract**
13. **bang_olufsen -> sensor** — `homeassistant/components/bang_olufsen/sensor.py:11`
    imports `SensorDeviceClass, SensorEntity, SensorStateClass`. **contract**
14. **matter -> climate** — `homeassistant/components/matter/climate.py:11`
    imports `ATTR_*, DEFAULT_*, PRESET_*, ClimateEntity, ClimateEntityDescription, ...`. **contract**
15. **bosch_alarm -> switch** — `homeassistant/components/bosch_alarm/switch.py:10`
    imports `SwitchEntity, SwitchEntityDescription`. **contract**
16. **aws_s3 -> backup** — `homeassistant/components/aws_s3/backup.py:12`
    imports `AgentBackup, BackupAgent, BackupAgentError, BackupNotFound,
    OnProgressCallback, suggested_filename`: implements the published BackupAgent
    ABC; AgentBackup/errors are that contract's signature types. **contract**
17. **goodwe -> number** — `homeassistant/components/goodwe/number.py:10`
    imports `NumberDeviceClass, NumberEntity, NumberEntityDescription`. **contract**
18. **google_mail -> application_credentials** — `homeassistant/components/google_mail/application_credentials.py:3`
    imports `AuthorizationServer`: typed return value of the documented
    application_credentials platform hook. **contract**
19. **zwave_js -> update** — `homeassistant/components/zwave_js/update.py:21`
    imports `UpdateDeviceClass, UpdateEntity, UpdateEntityDescription,
    UpdateEntityFeature, UpdateEntityStateAttribute`. **contract**
20. **homeassistant -> system_health** — `homeassistant/components/homeassistant/system_health.py:5`
    imports `system_health` package; uses `system_health.SystemHealthRegistration`
    in the documented system_health platform hook signature. **contract**

## Reading

The draw is dominated by the entity-platform idiom (sensor/climate/update/light
base classes): HA's cross-integration import mass is overwhelmingly subclassing
of published platform contracts, which is exactly the coupling channel hassfest's
blanket allow-list (ALLOWED_USED_COMPONENTS) sanctions without manifest
declaration. Functional sites (bluetooth scan, diagnostics redaction) and the one
model site (zone reading device_tracker state attributes) are the minority. No
intrusive site was drawn; deep-submodule imports occurred (http.data_validator)
but target public helpers, not underscore-private internals.
