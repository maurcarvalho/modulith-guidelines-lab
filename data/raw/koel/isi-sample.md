# ISI sample: koel/koel

- Clone URL: https://github.com/koel/koel.git
- Pinned SHA: 81a3ca88d727bbe51ccb4054b2a2ff3a796e19a4
- Clone date: 2026-07-17
- Sampling frame: 692 cross-module reference sites from `data/raw/koel/graph.json`
  (PSR-4 use-scan; tests outside graph scope, so all sites are non-test)
- Design: two-stage (module pair drawn proportional to reference-site weight,
  then one uniform-random site within the pair), seed 20260718, no duplicate
  sites; draw script `data/raw/koel/isi_draw.py`, drawn list `isi-drawn.json`
- Levels: Khononov four-level scale (contract / model / functional / intrusive).
  Corpus convention (same as the mastodon control): references to shared
  Eloquent models or repositories returning them = model; invocation of another
  module's service/helper logic or base-class inheritance = functional;
  integration-specific value objects, DTOs, or explicit `Contracts/` interfaces
  = contract; reaching into private internals = intrusive.
- First pass: LLM (evaluator agent), every snippet inspected in source;
  researcher verification sample pending per playbook §4 (10% target).

## Result

**ISI = 6/20 = 0.30** (contract 6, model 8, functional 6, intrusive 0).

The mass sits at model+functional (14/20): named modules consume core's
Eloquent models and repositories directly, and core calls named modules'
services directly. Contract-level sites exist only where koel deliberately
built value objects (scanning's ScanConfiguration/ScanResult, streamer's
RequestedStreamingConfig, integrations' ArtistInformation) or an explicit
interface (ScannerCacheStrategy). That is the expected texture for a group C
layer-first Laravel control: contracts appear opportunistically, not as a
boundary discipline.

## Sites

1. `app/Http/Controllers/Subsonic/DeleteInternetRadioStationController.php:9` [subsonic->core] target `App\Repositories\RadioStationRepository` — **model**. Injects core's repository, then operates on the returned Eloquent model directly (`$station->delete()`).
2. `app/Http/Controllers/Subsonic/GetInternetRadioStationsController.php:8` [subsonic->core] target `App\Models\User` — **model**. Core's Eloquent User as the docblock-typed request actor.
3. `app/Services/Integrations/MusicBrainzService.php:6` [integrations->core] target `App\Models\Artist` — **model**. Signature takes the Eloquent Artist; reads `$artist->is_unknown`, `$artist->name`.
4. `app/Http/Controllers/IndexController.php:7` [core->auth] target `App\Services\Auth\AuthenticationService` — **functional**. Calls `$auth->logUserIn($user)->toArray()`.
5. `app/Services/Auth/ProxyAuthService.php:9` [auth->core] target `App\Models\User` — **model**. Returns core's Eloquent User from `tryGetProxyAuthenticatedUserFromRequest()`.
6. `app/Http/Controllers/Subsonic/ScrobbleController.php:4` [subsonic->core] target `App\Http\Controllers\Controller` — **functional**. Inherits core's base controller (authorize/validation behavior via inheritance; whitebox reuse, annotated: Laravel idiom, arguably stronger than functional).
7. `app/Services/Auth/ProxyAuthService.php:8` [auth->core] target `App\Exceptions\ProxyAuthUserHeaderMissingException` — **contract** (annotated ambiguity). A proxy-auth-specific signal type with no state or behavior beyond message/context; it lives in core's flat Exceptions namespace only because the layer-first layout has no auth-owned exception dir.
8. `app/Http/Controllers/API/SetLastfmSessionKeyController.php:8` [core->integrations] target `App\Services\Integrations\LastfmService` — **functional**. `$lastfm->setUserSessionKey($user, $request->key)`.
9. `app/Pipelines/Encyclopedia/GetReleaseAndReleaseGroupMbidsForAlbum.php:4` [core->integrations] target `App\Http\Integrations\MusicBrainz\MusicBrainzConnector` — **functional**. Core pipeline sends a Saloon request through integrations' connector and parses the response JSON itself (`releases.0.release-group.id`); the schema knowledge is of the external API, not of the module's internals, hence functional not intrusive.
10. `app/Http/Controllers/Subsonic/GetStarred2Controller.php:11` [subsonic->core] target `App\Repositories\SongRepository` — **model**. Repository returning Eloquent collections.
11. `app/Http/Controllers/Subsonic/GetStarred2Controller.php:9` [subsonic->core] target `App\Repositories\AlbumRepository` — **model**. Same pattern; manipulates the returned models (`loadCount`, `loadSum`).
12. `app/Http/Controllers/Subsonic/StreamController.php:9` [subsonic->core] target `App\Values\RequestedStreamingConfig` — **contract**. Integration-specific value object built via `::make(...)` to configure the streamer.
13. `app/Console/Commands/ScanCommand.php:11` [core->scanning] target `App\Values\Scanning\ScanConfiguration` — **contract**. Scanning's own value object as the invocation payload.
14. `app/Http/Controllers/API/Artist/FetchArtistEventsController.php:9` [core->integrations] target `App\Services\Integrations\TicketmasterService` — **functional**. `searchEventForArtist($artist->name, $ip)`.
15. `app/Http/Controllers/Subsonic/GetUserController.php:10` [subsonic->core] target `App\Models\User` — **model**. Reads `$user->email`, `$user->role` off the Eloquent model.
16. `app/Listeners/DeleteNonExistingRecordsPostScan.php:9` [core->scanning] target `App\Values\Scanning\ScanResult` — **contract**. Consumes scanning's result value objects (`$result->path`) from the MediaScanCompleted event payload.
17. `app/Services/SongService.php:17` [core->scanning] target `App\Services\Scanners\Contracts\ScannerCacheStrategy` — **contract**. Explicit interface under a `Contracts/` dir, injected as `CacheStrategy`.
18. `app/Services/Integrations/EncyclopediaService.php:10` [integrations->core] target `App\Values\Artist\ArtistInformation` — **contract**. Core's ArtistInformation value object as the return DTO.
19. `app/Http/Responses/Subsonic/Resources/SearchResult2Resource.php:8` [subsonic->core] target `App\Models\User` — **model**. Eloquent User in the resource-rendering signature.
20. `app/Values/Scanning/ScanInformation.php:4` [scanning->core] target `App\Helpers\Encoding\TagFixer` — **functional**. Invokes core's tag-fixing helper logic during ID3 parsing.
