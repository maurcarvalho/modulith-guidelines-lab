# ISI sample-size sensitivity sample: koel

**Unverified LLM ratings.** These 60 labels are a machine first pass with no
author verification. They exist only for the sampling-sensitivity check of
`analysis/EXTENSION-PLAN.md` section E3. They do not replace or amend the frozen
20-site sample (`data/raw/koel/isi-sample.md`, `metrics.json`).

- Pinned SHA: 81a3ca88d727bbe51ccb4054b2a2ff3a796e19a4 (`workdir/koel` HEAD verified against `data/repos.csv`)
- Frame: 692 cross-module reference sites in `data/raw/koel/graph.json` (all non-test), the frame of the frozen sample.
- Design: two-stage, as in `data/raw/koel/isi_draw.py`: module pair drawn with probability proportional to its site count, then one uniform site within the pair; no duplicate sites.
- Seed: 20261118. Draw script: `scripts/isi_ext_draw_koel.py`; drawn list:
  `data/raw/koel/isi-ext-drawn.json`. The 20 frozen sites are excluded.
- Classifier: decision tree of `analysis/ISI_Classification_Rulebook.md`
  Section 2, with the Section 4 utility-function convention. Where a pattern of the frozen sample recurs, its logged convention is kept so the comparison isolates sample size: Eloquent models and repositories returning them = model; invoking a module service or inheriting a base class = functional; value objects, DTOs, signal exceptions, and Contracts interfaces = contract. The file:line column gives the actual `use` line; the frame records some lines one too low.
- Every site was opened in the source at the pinned SHA: the referencing code
  and the definition of the referenced target were both read.
- Summary: `python3 scripts/isi_ext_summarize.py koel` parses the table below
  and writes `data/derived/isi_ext_koel.json`.

## Result

| Sample | n | contract | model | functional | intrusive | ISI |
|---|---|---|---|---|---|---|
| frozen | 20 | 7 | 8 | 5 | 0 | 0.3500 |
| new | 60 | 18 | 18 | 24 | 0 | 0.3000 |
| combined | 80 | 25 | 26 | 29 | 0 | 0.3125 |

Absolute difference, new vs frozen: 0.0500.

## Rejected draws

None. Every drawn site is a real reference.

## Sites

Decision-tree keys: Q1 = Q1 yes: target is not a published integration surface; Q2 = Q2 yes: shared behavior, coordinated change; Q3 = Q3 yes: upstream internal domain model crosses the boundary; Q4 = Q4 yes, Q4a encapsulates: dedicated integration model; Q4-no = Q4 no leaf: plain call or name-only reference, primitives; S4 = Q2 no by Section 4 utility convention, then Q4 no leaf.

| id | draw | module pair | file:line | target | snippet | label | decided by | note |
|---|---|---|---|---|---|---|---|---|
| 1 | 1 | subsonic -> core | `app/Http/Responses/Subsonic/Resources/PlayQueueResource.php:5` | `App\Models\Song` | `static fn (Song $song) => SongResource::toArray($song, $user)` | model | Q3 | core Eloquent Song rendered directly |
| 2 | 2 | core -> podcast | `app/Console/Commands/SyncPodcastsCommand.php:6` | `App\Services\Podcast\ParallelPodcastSync` | `$this->parallelSync->execute($ids, $jobs, ...)` | functional | Q2 | core command drives podcast sync logic |
| 3 | 3 | auth -> core | `app/Http/Controllers/API/Auth/LoginWithCredentialsController.php:6` | `App\Http\Controllers\Controller` | `class LoginWithCredentialsController extends Controller` | functional | Q2 | base-class inheritance, frozen-sample convention (site 6) |
| 4 | 4 | podcast -> core | `app/Http/Controllers/API/Podcast/UnsubscribeFromPodcastController.php:7` | `App\Models\User` | `/** @param User $user */ ... $user->subscribedToPodcast($podcast)` | model | Q3 | core Eloquent User as the request actor |
| 5 | 5 | subsonic -> core | `app/Http/Controllers/Subsonic/GetCoverArtController.php:6` | `App\Http\Controllers\Controller` | `class GetCoverArtController extends Controller` | functional | Q2 | base-class inheritance |
| 6 | 6 | subsonic -> core | `app/Console/Commands/Subsonic/ShowApiKeyCommand.php:5` | `App\Repositories\UserRepository` | `$user = $this->userRepository->findOneByEmail(...); $user->subsonic_api_key` | model | Q3 | repository returns the Eloquent User |
| 7 | 7 | core -> auth | `app/Http/Controllers/API/ChangePasswordController.php:9` | `App\Services\Auth\TokenManager` | `$this->tokenManager->refreshApiToken($request->bearerToken() ?: '')->plainTextToken` | functional | Q2 | core invokes auth token logic |
| 8 | 8 | core -> podcast | `app/Models/Podcast.php:6` | `App\Casts\Podcast\CategoriesCast` | `'categories' => CategoriesCast::class` | model | Q3 | core model attribute takes the podcast module CategoryCollection shape; ambiguous with functional |
| 9 | 9 | subsonic -> core | `app/Http/Controllers/Subsonic/Search3Controller.php:9` | `App\Models\User` | `/** @param User $user */ public function __invoke(Search3Request $request, Authenticatable $user)` | model | Q3 | core Eloquent User |
| 10 | 10 | subsonic -> core | `app/Http/Controllers/Subsonic/SavePlayQueueController.php:8` | `App\Models\User` | `/** @param User $user */ ... $this->queueService->savePlayQueue(user: $user, ...)` | model | Q3 | core Eloquent User |
| 11 | 11 | core -> podcast | `app/Console/Commands/SyncPodcastsCommand.php:7` | `App\Services\Podcast\PodcastService` | `$this->podcastService->isPodcastObsolete($podcast); ->refreshPodcast($podcast)` | functional | Q2 | core command invokes podcast business logic |
| 12 | 12 | core -> scanning | `app/Events/MediaScanCompleted.php:5` | `App\Values\Scanning\ScanResultCollection` | `public ScanResultCollection $results` | contract | Q4 | scanning result value object as event payload (frozen site 16 pattern) |
| 13 | 13 | core -> integrations | `app/Http/Controllers/ViewSongOnITunesController.php:8` | `App\Services\Integrations\ITunesService` | `$url = $iTunesService->getTrackUrl($request->q, $album)` | functional | Q2 | core invokes the integration service |
| 14 | 14 | core -> scanning | `app/Providers/AppServiceProvider.php:26` | `App\Services\Scanners\ScannerNoCacheStrategy` | `app()->runningUnitTests() ? app(ScannerNoCacheStrategy::class) : app(ScannerCacheStrategy::class)` | contract | Q4-no | composition-root binding, name only; ambiguous (concrete class behind a Contracts interface) |
| 15 | 15 | core -> playlist | `app/Models/Playlist.php:12` | `App\Values\SmartPlaylist\SmartPlaylistRuleGroupCollection` | `@property ?SmartPlaylistRuleGroupCollection $rule_groups` | model | Q3 | playlist rule model stored on the core Playlist entity |
| 16 | 16 | subsonic -> core | `app/Http/Controllers/Subsonic/GetArtistController.php:5` | `App\Http\Controllers\Controller` | `class GetArtistController extends Controller` | functional | Q2 | base-class inheritance |
| 17 | 17 | subsonic -> core | `app/Http/Responses/Subsonic/Resources/SearchResult2Resource.php:6` | `App\Models\Artist` | `static fn (Artist $artist) => ArtistResource::toArray($artist, $user)` | model | Q3 | core Eloquent Artist |
| 18 | 18 | integrations -> core | `app/Services/Integrations/MusicBrainzService.php:16` | `App\Values\Artist\ArtistInformation` | `public function getArtistInformation(Artist $artist): ?ArtistInformation` | contract | Q4 | return DTO (frozen site 18 pattern) |
| 19 | 19 | integrations -> core | `app/Http/Integrations/Lastfm/Requests/GetArtistInfoRequest.php:7` | `App\Values\Artist\ArtistInformation` | `return ArtistInformation::make(url: object_get($artist, 'url'), bio: [...])` | contract | Q4 | DTO built from an external API response |
| 20 | 20 | subsonic -> core | `app/Http/Controllers/Subsonic/GetMusicDirectoryController.php:6` | `App\Http\Controllers\Controller` | `class GetMusicDirectoryController extends Controller` | functional | Q2 | base-class inheritance |
| 21 | 21 | integrations -> core | `app/Services/Integrations/TicketmasterService.php:10` | `App\Values\Ticketmaster\TicketmasterAttraction` | `$attractions->firstWhere(static function (TicketmasterAttraction $attraction) ...` | contract | Q4 | value object for external API data |
| 22 | 22 | subsonic -> core | `app/Http/Controllers/Subsonic/GetPlaylistsController.php:9` | `App\Repositories\PlaylistRepository` | `$playlists = $this->playlistRepository->getAllAccessibleByUser(...); $playlists->map(PlaylistResource::toArray(...))` | model | Q3 | repository returns Eloquent models |
| 23 | 23 | playlist -> core | `app/Services/Playlist/PlaylistCollaborationService.php:6` | `App\Exceptions\CannotRemoveOwnerFromPlaylistException` | `throw_if($playlist->ownedBy($user), CannotRemoveOwnerFromPlaylistException::class)` | contract | Q4 | stateless signal type (frozen site 7 pattern) |
| 24 | 24 | subsonic -> core | `app/Http/Controllers/Subsonic/GetPlayQueueController.php:5` | `App\Http\Controllers\Controller` | `class GetPlayQueueController extends Controller` | functional | Q2 | base-class inheritance |
| 25 | 25 | subsonic -> core | `app/Http/Requests/Subsonic/UpdatePlaylistRequest.php:5` | `App\Http\Requests\Request` | `class UpdatePlaylistRequest extends Request` | functional | Q2 | inherits core authorize() and rules() defaults |
| 26 | 26 | subsonic -> core | `app/Http/Requests/Subsonic/IdRequest.php:5` | `App\Http\Requests\Request` | `class IdRequest extends Request` | functional | Q2 | inherits core authorize() and rules() defaults |
| 27 | 27 | core -> playlist | `app/Http/Controllers/API/PlaylistSongController.php:8` | `App\Http\Requests\API\Playlist\RemoveSongsFromPlaylistRequest` | `public function destroy(Playlist $playlist, RemoveSongsFromPlaylistRequest $request) ... $request->songs` | contract | Q4 | typed request DTO with one validated field; ambiguous |
| 28 | 28 | core -> song-storage | `app/Services/Concerns/ScansAndStoresSong.php:9` | `App\Services\SongStorages\SongStorage` | `SongStorage $storage, ... $storage->getStorageType()` | contract | Q4 | abstract driver type used as an opaque abstraction; ambiguous |
| 29 | 29 | podcast -> core | `app/Services/Podcast/PodcastService.php:9` | `App\Models\Podcast` | `$podcast = Podcast::query()->create([...]); $podcast->update([...])` | model | Q3 | podcast service works on the core Eloquent Podcast |
| 30 | 30 | core -> integrations | `app/Console/Commands/DoctorCommand.php:19` | `App\Services\Integrations\SpotifyService` | `if (!SpotifyService::enabled()) ... $service->tryGetArtistImage('Pink Floyd')` | functional | Q2 | core command invokes the integration service |
| 31 | 31 | core -> auth | `app/Providers/AuthServiceProvider.php:6` | `App\Services\Auth\TokenManager` | `return app(TokenManager::class)->getUserFromPlainTextToken($token ?: '')` | functional | Q2 | core guard resolves users through auth token logic |
| 32 | 32 | streamer -> core | `app/Services/Streamer/Adapters/StreamerAdapter.php:6` | `App\Values\RequestedStreamingConfig` | `public function stream(Song $song, ?RequestedStreamingConfig $config = null);` | contract | Q4 | config value object (frozen site 12 pattern) |
| 33 | 33 | podcast -> core | `app/Services/Podcast/PodcastService.php:6` | `App\Exceptions\FailedToParsePodcastFeedException` | `throw FailedToParsePodcastFeedException::create($url, $exception)` | contract | Q4 | signal type, primitives in |
| 34 | 34 | auth -> core | `app/Services/Auth/ProxyAuthService.php:5` | `App\Attributes\RequiresPlus` | `#[RequiresPlus] class ProxyAuthService` | contract | S4 | declarative license-gate marker, one int field |
| 35 | 35 | core -> integrations | `app/Console/Commands/FetchArtworkCommand.php:10` | `App\Services\Integrations\MusicBrainzService` | `if (!SpotifyService::enabled() && !MusicBrainzService::enabled())` | functional | Q2 | core flow depends on the integration enablement rule |
| 36 | 36 | subsonic -> core | `app/Http/Controllers/Subsonic/GetPlayQueueController.php:9` | `App\Services\QueueService` | `$state = $this->queueService->getQueueState($user)` | functional | Q2 | subsonic invokes core queue logic |
| 37 | 37 | auth -> core | `app/Http/Controllers/API/Auth/TwoFactor/ConfirmController.php:5` | `App\Http\Controllers\Controller` | `class ConfirmController extends Controller` | functional | Q2 | base-class inheritance |
| 38 | 38 | song-storage -> core | `app/Services/SongStorages/S3LambdaStorage.php:11` | `App\Models\User` | `public function storeUploadedFile(string $uploadedFilePath, User $uploader): UploadReference` | model | Q3 | core Eloquent User in the signature |
| 39 | 39 | subsonic -> core | `app/Services/Subsonic/FavoriteTargetResolver.php:9` | `App\Repositories\ArtistRepository` | `foreach ($this->artistRepository->getMany(...) as $artist)` | model | Q3 | repository returns Eloquent models |
| 40 | 40 | subsonic -> core | `app/Http/Controllers/Subsonic/GetAlbumController.php:5` | `App\Http\Controllers\Controller` | `class GetAlbumController extends Controller` | functional | Q2 | base-class inheritance |
| 41 | 41 | core -> playlist | `app/Listeners/MakePlaylistSongsPublic.php:6` | `App\Services\Playlist\PlaylistService` | `$this->service->makePlaylistContentPublic($event->token->playlist)` | functional | Q2 | core listener triggers playlist business logic |
| 42 | 42 | song-storage -> core | `app/Services/SongStorages/SftpStorage.php:6` | `App\Helpers\Ulid` | `artifact_path(sprintf('tmp/%s_%s', Ulid::generate(), basename($path)))` | contract | S4 | domain-free id helper |
| 43 | 43 | core -> auth | `app/Http/Controllers/API/GetOneTimeTokenController.php:7` | `App\Services\Auth\AuthenticationService` | `response()->json(['token' => \$auth->generateOneTimeToken(\$user)])` | functional | Q2 | core invokes auth logic |
| 44 | 44 | core -> integrations | `app/Jobs/ScrobbleJob.php:7` | `App\Services\Integrations\LastfmService` | `$lastfmService->scrobble($this->song, $this->user, $this->timestamp)` | functional | Q2 | core job triggers integration behavior |
| 45 | 45 | song-storage -> core | `app/Services/SongStorages/S3LambdaStorage.php:8` | `App\Models\Album` | `$album = Album::getOrCreate($albumArtist, $albumName)` | model | Q3 | core Eloquent Album |
| 46 | 46 | subsonic -> playlist | `app/Http/Controllers/Subsonic/CreatePlaylistController.php:13` | `App\Values\Playlist\PlaylistCreateData` | `PlaylistCreateData::make(name: $request->name, playableIds: $request->songId)` | contract | Q4 | input DTO |
| 47 | 47 | integrations -> core | `app/Services/Integrations/SpotifyService.php:6` | `App\Models\Album` | `public function tryGetAlbumCover(Album $album): ?string` | model | Q3 | core Eloquent Album in the signature |
| 48 | 48 | subsonic -> core | `app/Http/Controllers/Subsonic/GetArtistInfo2Controller.php:10` | `App\Services\Contracts\Encyclopedia` | `private readonly Encyclopedia $encyclopedia ... ->getArtistInformation($artist)` | contract | Q4 | interface under a Contracts directory (frozen site 17 pattern) |
| 49 | 49 | playlist -> core | `app/Services/Playlist/SmartPlaylistService.php:5` | `App\Exceptions\NonSmartPlaylistException` | `throw_unless($playlist->is_smart, NonSmartPlaylistException::create($playlist))` | contract | Q4 | signal type |
| 50 | 50 | auth -> core | `app/Services/Auth/AuthenticationService.php:7` | `App\Exceptions\RequiresTwoFactorException` | `throw_if($user->hasTwoFactorEnabled(), RequiresTwoFactorException::class)` | contract | Q4 | stateless signal type |
| 51 | 51 | subsonic -> core | `app/Http/Controllers/Subsonic/UpdateInternetRadioStationController.php:11` | `App\Values\Radio\RadioStationUpdateData` | `$this->radioService->updateRadioStation($station, RadioStationUpdateData::make(...))` | contract | Q4 | input DTO |
| 52 | 52 | song-storage -> core | `app/Services/SongStorages/SftpStorage.php:5` | `App\Enums\SongStorageType` | `public function getStorageType(): SongStorageType { return SongStorageType::SFTP; }` | model | Q3 | core domain enum, also the cast of Song.storage |
| 53 | 53 | subsonic -> core | `app/Http/Requests/Subsonic/FavoriteRequest.php:5` | `App\Http\Requests\Request` | `class FavoriteRequest extends Request` | functional | Q2 | inherits core authorize() and rules() defaults |
| 54 | 54 | integrations -> core | `app/Http/Integrations/LemonSqueezy/Requests/ValidateLicenseRequest.php:5` | `App\Models\License` | `'license_key' => \$this->license->key, 'instance_id' => \$this->license->instance->id` | model | Q3 | reads the core Eloquent License |
| 55 | 55 | core -> integrations | `app/Http/Controllers/LastfmController.php:8` | `App\Services\Integrations\LastfmService` | `$this->lastfm->getSessionKey($request->token); ->setUserSessionKey($this->currentUser, $sessionKey)` | functional | Q2 | core invokes integration behavior |
| 56 | 56 | core -> song-storage | `app/Services/Transcoding/WebDAVTranscodingStrategy.php:8` | `App\Services\SongStorages\WebDAVStorage` | `$storage = app(WebDAVStorage::class); $tmpSource = $storage->copyToLocal(...)` | functional | Q2 | core calls a concrete driver, copy then transcode then delete |
| 57 | 57 | subsonic -> core | `app/Http/Responses/Subsonic/Resources/SearchResultResource.php:7` | `App\Models\Song` | `static fn (Song $song) => SongResource::toArray($song, $user)` | model | Q3 | core Eloquent Song |
| 58 | 58 | song-storage -> core | `app/Services/SongStorages/S3LambdaStorage.php:13` | `App\Repositories\UserRepository` | `$user = $this->userRepository->getOrCreateFirstAdmin()` | model | Q3 | repository returns the Eloquent User |
| 59 | 59 | subsonic -> core | `app/Http/Controllers/Subsonic/UnstarController.php:9` | `App\Services\FavoriteService` | `$this->favoriteService->batchUndoFavorite($targets, $user)` | functional | Q2 | subsonic triggers core favorite logic |
| 60 | 60 | podcast -> core | `app/Services/Podcast/PodcastService.php:15` | `App\Services\Network\Network` | `if (!$this->network->isSafeUrl($enclosureUrl))` | contract | S4 | domain-free URL safety helper, string in and bool out |
