# ISI sample: instructure/canvas-lms

- Repo: instructure/canvas-lms
- Clone URL: https://github.com/instructure/canvas-lms.git
- Pinned SHA: 1c9f0bb8013ed69c4f2efe11fd483025469b7e6c
- Clone date: 2026-07-17
- Sampling: protocol step 9 two-stage design; module pairs drawn with probability
  proportional to reference-site weight, then one uniform-random non-test site per
  drawn pair (with replacement over pairs, duplicate concrete sites redrawn).
  Command: `python3 scripts/canvas_isi_sample.py workdir/canvas-lms
  data/module-maps/canvas-lms.json 42 20` (seed 42, recorded in commands.sh).
- Site frame: 1,445 cross-module reference sites over 86 module pairs
  (constant-resolution scan of scripts/canvas_graph.py; tests excluded).
- Classification: Khononov four-level integration strength
  (contract / model / functional / intrusive). First pass by the evaluator agent
  (LLM), classification rule logged below; researcher verification pending
  (verified_share 0.0).

Classification rule applied: reference to the counterpart module's designed
facade, public registration API, or public exception/constant surface = contract;
reference to an inner entity/attribute of the counterpart's data model = model;
invocation or mixin of the counterpart's behavior outside a designed facade
(include/extend of implementation modules, host-domain operations inside gems)
= functional; privacy bypass, `send` to private methods, namespace reopening =
intrusive.

| # | Edge | Site | Constant | Level |
|---|------|------|----------|-------|
| 01 | canvas-core -> dynamic_settings | app/models/canvadoc.rb:94 | DynamicSettings | contract |
| 02 | canvas-core -> incoming_mail_processor | app/messages/conversation_message.email.html.erb:49 | IncomingMailProcessor::MailboxAccount | model |
| 03 | canvas-core -> canvas_http | app/models/importers/context_module_importer.rb:279 | CanvasHttp::RelativeUriError | contract |
| 04 | canvas-core -> event_stream | app/models/auditors/grade_change.rb:434 | EventStream::IndexStrategy::ActiveRecord | functional |
| 05 | account_reports -> canvas-core | gems/plugins/account_reports/lib/account_reports/developer_key_reports.rb:94 | Account | functional |
| 06 | account_reports -> canvas-core | gems/plugins/account_reports/lib/account_reports.rb:102 | Canvas::Plugin | contract |
| 07 | canvas-core -> canvas_errors | config/initializers/sentry.rb:101 | CanvasErrors | contract |
| 08 | canvas-core -> config_file | config/initializers/inst_statsd.rb:23 | ConfigFile | contract |
| 09 | canvas-core -> broadcast_policy | config/initializers/broadcast_policy.rb:25 | BroadcastPolicy::ClassMethods | functional |
| 10 | canvas-core -> canvas_sanitize | app/views/quizzes/quizzes/_display_question.html.erb:388 | CanvasSanitize::SANITIZE | contract |
| 11 | canvas-core -> config_file | app/models/etherpad_collaboration.rb:43 | ConfigFile | contract |
| 12 | canvas-core -> live_events | lib/health_checks.rb:153 | LiveEvents | intrusive |
| 13 | canvas-core -> html_text_helper | app/models/quizzes/quiz_statistics/item_analysis/item.rb:22 | HtmlTextHelper | functional |
| 14 | canvas-core -> canvas_http | app/controllers/application_controller.rb:2150 | CanvasHttp::CircuitBreakerError | contract |
| 15 | incoming_mail_processor -> canvas_errors | gems/incoming_mail_processor/lib/incoming_mail_processor/incoming_message_processor.rb:335 | CanvasErrors | contract |
| 16 | bookmarked_collection -> canvas-core | gems/bookmarked_collection/lib/bookmarked_collection/simple_bookmarker.rb:158 | Canvas::ICU | functional |
| 17 | attachment_fu -> canvas-core | gems/attachment_fu/lib/attachment_fu/backends/s3_backend.rb:174 | Canvas | functional |
| 18 | canvas-core -> config_file | app/models/bounce_notification_processor.rb:33 | ConfigFile | contract |
| 19 | canvas-core -> incoming_mail_processor | config/initializers/outgoing_mail.rb:54 | IncomingMailProcessor::MailboxAccount | model |
| 20 | canvas-core -> autoextend | config/initializers/instrument_tls_ciphers.rb:68 | Autoextend | contract |

## Snippets and per-site reasoning

01. `secret = DynamicSettings.find(service: "canvadoc", default_ttl: 5.minutes)["secret"]`
    -- gem's designed top-level lookup API. contract.
02. `elsif IncomingMailProcessor::MailboxAccount.reply_to_enabled`
    -- reads a class-level attribute of the gem's inner entity class from a host
    mailer view. model.
03. `rescue URI::InvalidURIError, ArgumentError, CanvasHttp::RelativeUriError, CanvasHttp::InsecureUriError`
    -- public exception types of the gem. contract.
04. `EventStream::IndexStrategy::ActiveRecord.for_ar_scope(Auditors::ActiveRecord::GradeChangeRecord, scope, options)`
    -- host invokes a nested strategy implementation two namespaces deep, passing
    its own AR scope; behavior integration outside a facade. functional.
05. `Account.site_admin.shard.activate do` -- plugin gem executes host domain
    operations (Account model + Switchman shard activation). functional.
06. `settings = Canvas::Plugin.find(:account_reports).settings` -- host's plugin
    registry, the designed integration point for plugin engines. contract.
07. `CanvasErrors.register!(:sentry_notification) do |exception, data, level|`
    -- gem's public callback-registration API. contract.
08. `settings = ConfigFile.load("statsd")&.dup` -- gem's public API. contract.
09. `ActiveRecord::Base.extend BroadcastPolicy::ClassMethods` -- host mixes the
    gem's macro module into AR base; behavior/mixin integration. functional.
10. `user_content(Sanitize.clean(... , CanvasSanitize::SANITIZE), ...)` -- gem's
    public sanitization-config constant, its designed product. contract.
11. `Canvas::Plugin.find(:etherpad).settings || ConfigFile.load("etherpad.yml")`
    -- sampled reference is ConfigFile.load, the gem's public API. contract.
12. `stream_name: LiveEvents.send(:client).stream_name` -- host bypasses method
    privacy with `send(:client)` to reach the gem's internal client. intrusive.
13. `include HtmlTextHelper` -- mixin of the gem's helper implementation into a
    host class. functional.
14. `rescue_from CanvasHttp::CircuitBreakerError, with: :rescue_expected_error_type`
    -- public exception type. contract.
15. `CanvasErrors.capture_exception(self.class.error_report_category, e, {})`
    -- gem-to-gem use of canvas_errors' public API. contract.
16. `locale = defined?(Canvas::ICU) ? Canvas::ICU.locale_for_collation : :default`
    -- gem calls host utility behavior, guarded with defined?(). functional
    (guarded-edge annotation in module map).
17. `elsif defined?(Canvas)\n  (Canvas.load_config_file_or_consul("amazon_s3") || {})...`
    -- gem branches on host presence and calls host config behavior. functional
    (guarded).
18. `ConfigFile.load("bounce_notifications").try(:symbolize_keys).try(:freeze)`
    -- gem's public API. contract.
19. `IncomingMailProcessor::MailboxAccount.reply_to_enabled = config[:reply_to_disabled].blank?`
    -- host writes a class-level attribute on the gem's inner entity class. model.
20. `Autoextend.hook(:"Net::LDAP::Connection", InstrumentTLSCiphersInNetLDAP::ClassMethods, method: :prepend, singleton: true)`
    -- gem's designed hook-registration API. contract.

## Tally

- contract: 11 (sites 01, 03, 06, 07, 08, 10, 11, 14, 15, 18, 20)
- model: 2 (02, 19)
- functional: 6 (04, 05, 09, 13, 16, 17)
- intrusive: 1 (12)

ISI = 11 / 20 = 0.55 (paper default >= 0.8 not met).
Binomial 95% CI (Wilson): approx [0.34, 0.74].

Note: the pair-weighted first stage concentrates draws on host<->gem pairs (the
site mass lives there: canvas-core is an endpoint of 18 of 20 drawn sites); the
utility gems' facades produce many contract-level sites, while gem->host sites
(the undeclared direction) sampled as functional in all three draws (05, 16, 17).
