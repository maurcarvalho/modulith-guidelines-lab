# mastodon/mastodon — module map, independent second pass

Repo: https://github.com/mastodon/mastodon — SHA 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456 — second pass 2026-07-18 (ruby-rails evaluator; first-pass artifacts NOT consulted).
No packwerk/package.yml, no engines/gemspecs, no bounded-context config: group-C vanilla Rails, so method = structural convention (playbook §2 priority 3).
Rails layer dirs (app/models, app/controllers, ...) are layers, not modules; modules are domain Zeitwerk namespaces that cut across layers.
Inclusion criterion: domain-oriented namespace with >= 3 .rb files under app/; 16 qualify: activitypub, admin, fasp, trends, webhooks, web_push (Web::), annual_report, account_suggestions, user_settings, terms_of_service, node_info, rss, seo, vacuum, search_importer (Importer::), translation_service.
Overlap rule: deepest matching namespace dir wins (admin/fasp -> fasp, admin/trends -> trends, api/v1/admin -> admin); residual catch-all applies last.
Residual "core" = everything else under app/ (Account, Status, Notification, feeds, media, most services/controllers): a flat Rails domain, legal residual, not a designed module; estimated named coverage ~450/1247 app .rb files (~36%).
Excluded from the Ruby module map: app/javascript (frontend workspace), streaming/ (Node sidecar), spec/, lib/ (framework patches + lib/mastodon CLI/infra), db/, config/, vendored/generated dirs.
Rejected as modules: concerns/ (shared by design), form/ (form-object layer), api version dirs and serializers/rest (delivery layer), scheduler/ (worker organization), app/chewy (tool-oriented, kin to search but not domain-named), single-file namespaces ostatus and import (residual).
Caveat: constant-scan graphs on this map have limited precision (metaprogramming, class_name: strings, Rails string refs invisible); admin/trends/fasp nesting means constant prefixes (Admin::Trends::*) and domain assignment diverge, and the specificity rule above is the recorded tiebreak.
