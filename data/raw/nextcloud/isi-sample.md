# ISI sample: nextcloud/server

- Clone URL: https://github.com/nextcloud/server.git
- Pinned SHA: 89adeb73423b48d82bca13830b4eca567f75cf3d
- Clone date: 2026-07-17
- Sampling: two-stage per protocol step 9. Stage 1: module pairs drawn with
  probability proportional to reference-site weight (site frame 21,510 sites,
  pair frame 97 pairs, data/raw/nextcloud/cross_sites.csv). Stage 2: one
  uniform-random non-test site within the drawn pair, deduplicated. Seed 20261118
  (scripts/nextcloud_graph.py; command in data/raw/nextcloud/commands.sh).
- Classification: decision tree of analysis/ISI_Classification_Rulebook.md Section 2
  with the Section 4 utility convention; LLM first pass, unverified
  (verified_share 0.0), provisional by construction (held-out replication).
- Result: **ISI = 19/20 contract = 0.95** (model 0, functional 1, intrusive 0).
  Utility-convention sites: 3 (all contract under either reading, since the helpers live in the OCP public namespace).
- Sampling texture: 19 of 20 draws are app -> core references into the OCP public
  namespace, which holds 91% of all cross-module sites. App-to-app and core-to-app
  sites (420 of 21,510) are where non-contract coupling concentrates and are
  reached by one draw; a 20-site weighted sample describes the dominant traffic, not the tail.

| # | Pair | Site | Target | Kind | Level |
|---|------|------|--------|------|-------|
| 1 | user_ldap -> core | apps/user_ldap/lib/User_LDAP.php:23 | OCP\User\Backend\ILimitAwareCountUsersBackend | use | contract |
| 2 | dav -> core | apps/dav/lib/BackgroundJob/UploadCleanup.php:49 | OCP\User\Exceptions\UserNotFoundException | code | contract |
| 3 | comments -> core | apps/comments/lib/Activity/Listener.php:14 | OCP\Files\Config\IMountProviderCollection | use | contract |
| 4 | dav -> core | apps/dav/lib/Connector/Sabre/ServerFactory.php:57 | OCP\ITagManager | code | contract |
| 5 | files_sharing -> core | apps/files_sharing/lib/Listener/ShareInteractionListener.php:63 | OCP\Share\IShare | code | contract |
| 6 | provisioning_api -> core | apps/provisioning_api/lib/Controller/AppsController.php:124 | OCP\App\AppPathNotFoundException | code | contract |
| 7 | profile -> core | apps/profile/lib/AppInfo/Application.php:14 | OCP\AppFramework\App | use | contract |
| 8 | dav -> core | apps/dav/lib/SystemTag/SystemTagMappingNode.php:11 | OCP\IUser | use | contract |
| 9 | core -> dav | lib/private/Calendar/Manager.php:14 | OCA\DAV\CalDAV\Auth\CustomPrincipalPlugin | use | functional |
| 10 | dav -> core | apps/dav/lib/DAV/GroupPrincipalBackend.php:190 | OCP\Constants | code | contract |
| 11 | settings -> core | apps/settings/lib/WellKnown/SecurityTxtHandler.php:18 | OCP\Http\WellKnown\IHandler | code | contract |
| 12 | user_status -> core | apps/user_status/lib/Listener/OutOfOfficeStatusListener.php:50 | OCP\User\Events\OutOfOfficeScheduledEvent | code | contract |
| 13 | dav -> core | apps/dav/lib/CalDAV/Federation/FederationSharingService.php:17 | OCP\Federation\ICloudFederationFactory | use | contract |
| 14 | dav -> core | apps/dav/lib/Command/ExportCalendar.php:69 | OCP\Calendar\ICalendarExport | code | contract |
| 15 | dav -> core | apps/dav/lib/Migration/DeleteSchedulingObjects.php:15 | OCP\BackgroundJob\IJobList | use | contract |
| 16 | dav -> core | apps/dav/lib/Migration/Version1029Date20231004091403.php:29 | OCP\DB\Types | code | contract |
| 17 | dav -> core | apps/dav/lib/Upload/ChunkingV2Plugin.php:21 | OCP\AppFramework\Http | use | contract |
| 18 | dav -> core | apps/dav/lib/CalDAV/Reminder/Backend.php:29 | OCP\IDBConnection | code | contract |
| 19 | sharebymail -> core | apps/sharebymail/lib/ShareByMailProvider.php:70 | OCP\Activity\IManager | code | contract |
| 20 | settings -> core | apps/settings/lib/SetupChecks/AppDirsWithDifferentOwner.php:13 | OCP\SetupCheck\ISetupCheck | use | contract |

## Per-site rationale and snippets

### 1. user_ldap -> core : contract

`apps/user_ldap/lib/User_LDAP.php:23` -> `OCP\User\Backend\ILimitAwareCountUsersBackend`

```php
20: use OCP\LDAP\Exceptions\MultipleUsersReturnedException;
21: use OCP\Notification\IManager as INotificationManager;
22: use OCP\User\Backend\ICountMappedUsersBackend;
23: use OCP\User\Backend\ILimitAwareCountUsersBackend;
24: use OCP\User\Backend\IPropertyPermissionBackend;
25: use OCP\User\Backend\IProvideEnabledStateBackend;
26: use OCP\UserInterface;
27: use Override;
```

Other uses in file:

```php
30: class User_LDAP extends BackendUtility implements IUserBackend, UserInterface, IUserLDAP, ILimitAwareCountUsersBackend, ICountMappedUsersBackend, IProvideEnabledStateBackend, IPropertyPermissionBackend {
```

Rationale: app class implements an OCP user-backend capability interface; Q4 dedicated integration model.

### 2. dav -> core : contract

`apps/dav/lib/BackgroundJob/UploadCleanup.php:49` -> `OCP\User\Exceptions\UserNotFoundException`

```php
46: 			/** @var Folder $uploads */
47: 			$uploads = $userRoot->get('uploads');
48: 			$uploadFolder = $uploads->get($folder);
49: 		} catch (NotFoundException|UserNotFoundException $e) {
50: 			$this->jobList->remove(self::class, $argument);
51: 			return;
52: 		}
53: 
```

Other uses in file:

```php
21: use OCP\User\Exceptions\UserNotFoundException;
```

Rationale: catches an OCP exception type; Q4.

### 3. comments -> core : contract

`apps/comments/lib/Activity/Listener.php:14` -> `OCP\Files\Config\IMountProviderCollection`

```php
11: use OCP\Activity\IManager;
12: use OCP\App\IAppManager;
13: use OCP\Comments\CommentsEvent;
14: use OCP\Files\Config\IMountProviderCollection;
15: use OCP\Files\IRootFolder;
16: use OCP\IUser;
17: use OCP\IUserSession;
18: use OCP\Share\IShareHelper;
```

Other uses in file:

```php
25: protected IMountProviderCollection $mountCollection,
```

Rationale: constructor-injected OCP service interface; Q4.

### 4. dav -> core : contract

`apps/dav/lib/Connector/Sabre/ServerFactory.php:57` -> `OCP\ITagManager`

```php
54: 		private IDBConnection $databaseConnection,
55: 		private IUserSession $userSession,
56: 		private IMountManager $mountManager,
57: 		private ITagManager $tagManager,
58: 		private IRequest $request,
59: 		private IPreview $previewManager,
60: 		private IEventDispatcher $eventDispatcher,
61: 		private IL10N $l10n,
```

Other uses in file:

```php
38: use OCP\ITagManager;
197: \OCP\Server::get(ITagManager::class),
```

Rationale: constructor-injected OCP service interface; Q4.

### 5. files_sharing -> core : contract

`apps/files_sharing/lib/Listener/ShareInteractionListener.php:63` -> `OCP\Share\IShare`

```php
60: 					$interactionEvent->setFederatedCloudId($sharedWith->getCloudId());
61: 				}
62: 				break;
63: 			case IShare::TYPE_EMAIL:
64: 				$interactionEvent->setEmail($share->getSharedWith());
65: 				break;
66: 			case IShare::TYPE_REMOTE:
67: 				$interactionEvent->setFederatedCloudId($share->getSharedWith());
```

Other uses in file:

```php
18: use OCP\Share\IShare;
25: IShare::TYPE_USER,
26: IShare::TYPE_EMAIL,
27: IShare::TYPE_REMOTE,
57: case IShare::TYPE_USER:
66: case IShare::TYPE_REMOTE:
```

Rationale: OCP share interface constants (share type enum) read by a listener; published language, Q4.

### 6. provisioning_api -> core : contract

`apps/provisioning_api/lib/Controller/AppsController.php:124` -> `OCP\App\AppPathNotFoundException`

```php
121: 			$this->appManager->enableApp($app);
122: 		} catch (\InvalidArgumentException $e) {
123: 			throw new OCSException($e->getMessage(), OCSController::RESPOND_UNAUTHORISED);
124: 		} catch (AppPathNotFoundException|AppNotFoundException $e) {
125: 			throw new OCSException('The request app was not found', OCSController::RESPOND_NOT_FOUND);
126: 		}
127: 		return new DataResponse();
128: 	}
```

Other uses in file:

```php
14: use OCP\App\AppPathNotFoundException;
```

Rationale: catches an OCP exception type; Q4.

### 7. profile -> core : contract

`apps/profile/lib/AppInfo/Application.php:14` -> `OCP\AppFramework\App`

```php
11: 
12: use OCA\Profile\Listener\ProfilePickerReferenceListener;
13: use OCA\Profile\Reference\ProfilePickerReferenceProvider;
14: use OCP\AppFramework\App;
15: use OCP\AppFramework\Bootstrap\IBootContext;
16: use OCP\AppFramework\Bootstrap\IBootstrap;
17: use OCP\AppFramework\Bootstrap\IRegistrationContext;
18: use OCP\Collaboration\Reference\RenderReferenceEvent;
```

Other uses in file:

```php
25: class Application extends App implements IBootstrap {
```

Rationale: extends the OCP application base class, the designated bootstrap extension point; Q4.

### 8. dav -> core : contract

`apps/dav/lib/SystemTag/SystemTagMappingNode.php:11` -> `OCP\IUser`

```php
8: 
9: namespace OCA\DAV\SystemTag;
10: 
11: use OCP\IUser;
12: use OCP\SystemTag\ISystemTag;
13: use OCP\SystemTag\ISystemTagManager;
14: use OCP\SystemTag\ISystemTagObjectMapper;
15: use OCP\SystemTag\TagNotFoundException;
```

Other uses in file:

```php
28: private IUser $user,
```

Rationale: OCP user interface as a typed constructor argument; Q4.

### 9. core -> dav : functional (sequential)

`lib/private/Calendar/Manager.php:14` -> `OCA\DAV\CalDAV\Auth\CustomPrincipalPlugin`

```php
11: 
12: use DateTimeInterface;
13: use OC\AppFramework\Bootstrap\Coordinator;
14: use OCA\DAV\CalDAV\Auth\CustomPrincipalPlugin;
15: use OCA\DAV\Db\PropertyMapper;
16: use OCA\DAV\ServerFactory;
17: use OCP\AppFramework\Utility\ITimeFactory;
18: use OCP\Calendar\Exceptions\CalendarException;
```

Other uses in file:

```php
464: /** @var CustomPrincipalPlugin $plugin */
```

Rationale: core drives the dav app's internal Sabre server: fetches the auth plugin by string id, sets the principal, then invokes a scheduling POST; target is an app class with no public surface and the steps must run in order; Q2 sequential.

### 10. dav -> core : contract [utility convention]

`apps/dav/lib/DAV/GroupPrincipalBackend.php:190` -> `OCP\Constants`

```php
187: 			$restrictGroups = $this->groupManager->getUserGroupIds($user);
188: 		}
189: 
190: 		$searchLimit = $this->config->getSystemValueInt('sharing.maxAutocompleteResults', Constants::SHARING_MAX_AUTOCOMPLETE_RESULTS_DEFAULT);
191: 		if ($searchLimit <= 0) {
192: 			$searchLimit = null;
193: 		}
194: 		foreach ($searchProperties as $prop => $value) {
```

Other uses in file:

```php
11: use OCP\Constants;
```

Rationale: OCP constant used as a config default; domain-free value, Section 4 utility convention.

### 11. settings -> core : contract

`apps/settings/lib/WellKnown/SecurityTxtHandler.php:18` -> `OCP\Http\WellKnown\IHandler`

```php
15: use OCP\Http\WellKnown\IRequestContext;
16: use OCP\Http\WellKnown\IResponse;
17: 
18: class SecurityTxtHandler implements IHandler {
19: 	#[\Override]
20: 	public function handle(string $service, IRequestContext $context, ?IResponse $previousResponse): ?IResponse {
21: 		if ($service !== 'security.txt') {
22: 			return $previousResponse;
```

Other uses in file:

```php
14: use OCP\Http\WellKnown\IHandler;
```

Rationale: implements an OCP well-known handler interface; Q4.

### 12. user_status -> core : contract

`apps/user_status/lib/Listener/OutOfOfficeStatusListener.php:50` -> `OCP\User\Events\OutOfOfficeScheduledEvent`

```php
47: 			return;
48: 		}
49: 
50: 		if ($event instanceof OutOfOfficeScheduledEvent
51: 			|| $event instanceof OutOfOfficeChangedEvent
52: 			|| $event instanceof OutOfOfficeStartedEvent
53: 			|| $event instanceof OutOfOfficeEndedEvent
54: 		) {
```

Other uses in file:

```php
20: use OCP\User\Events\OutOfOfficeScheduledEvent;
28: * @template-implements IEventListener<OutOfOfficeScheduledEvent|OutOfOfficeChangedEvent|OutOfOfficeClearedEvent|OutOfOfficeStartedEvent|OutOfOfficeEndedEvent>
```

Rationale: instanceof on an OCP typed event; Q4, event is an integration-specific model.

### 13. dav -> core : contract

`apps/dav/lib/CalDAV/Federation/FederationSharingService.php:17` -> `OCP\Federation\ICloudFederationFactory`

```php
14: use OCA\DAV\DAV\Sharing\IShareable;
15: use OCA\DAV\DAV\Sharing\SharingMapper;
16: use OCP\AppFramework\Http;
17: use OCP\Federation\ICloudFederationFactory;
18: use OCP\Federation\ICloudFederationProviderManager;
19: use OCP\IURLGenerator;
20: use OCP\IUserManager;
21: use OCP\OCM\Exceptions\OCMProviderException;
```

Other uses in file:

```php
31: private readonly ICloudFederationFactory $federationFactory,
```

Rationale: constructor-injected OCP federation factory interface; Q4.

### 14. dav -> core : contract

`apps/dav/lib/Command/ExportCalendar.php:69` -> `OCP\Calendar\ICalendarExport`

```php
66: 			throw new InvalidArgumentException("Calendar <$calendarId> not found.");
67: 		}
68: 		$calendar = $calendars[0];
69: 		if (!$calendar instanceof ICalendarExport) {
70: 			throw new InvalidArgumentException("Calendar <$calendarId> does not support exporting");
71: 		}
72: 		// construct options object
73: 		$options = new CalendarExportOptions();
```

Other uses in file:

```php
14: use OCP\Calendar\ICalendarExport;
```

Rationale: instanceof on an OCP capability interface; Q4.

### 15. dav -> core : contract

`apps/dav/lib/Migration/DeleteSchedulingObjects.php:15` -> `OCP\BackgroundJob\IJobList`

```php
12: use OCA\DAV\BackgroundJob\DeleteOutdatedSchedulingObjects;
13: use OCA\DAV\CalDAV\CalDavBackend;
14: use OCP\AppFramework\Utility\ITimeFactory;
15: use OCP\BackgroundJob\IJobList;
16: use OCP\Migration\IOutput;
17: use OCP\Migration\IRepairStepExpensive;
18: 
19: class DeleteSchedulingObjects implements IRepairStepExpensive {
```

Other uses in file:

```php
21: private IJobList $jobList,
```

Rationale: constructor-injected OCP job list interface; Q4.

### 16. dav -> core : contract [utility convention]

`apps/dav/lib/Migration/Version1029Date20231004091403.php:29` -> `OCP\DB\Types`

```php
26: 
27: 		if (!$schema->hasTable('dav_absence')) {
28: 			$table = $schema->createTable('dav_absence');
29: 			$table->addColumn('id', Types::INTEGER, [
30: 				'autoincrement' => true,
31: 				'notnull' => true,
32: 				'length' => 4,
33: 			]);
```

Other uses in file:

```php
14: use OCP\DB\Types;
34: $table->addColumn('user_id', Types::STRING, [
38: $table->addColumn('first_day', Types::STRING, [
42: $table->addColumn('last_day', Types::STRING, [
46: $table->addColumn('status', Types::STRING, [
50: $table->addColumn('message', Types::TEXT, [
```

Rationale: OCP column type constants in a migration; domain-free helper, Section 4 utility convention.

### 17. dav -> core : contract [utility convention]

`apps/dav/lib/Upload/ChunkingV2Plugin.php:21` -> `OCP\AppFramework\Http`

```php
18: use OC_Hook;
19: use OCA\DAV\Connector\Sabre\Directory;
20: use OCA\DAV\Connector\Sabre\File;
21: use OCP\AppFramework\Http;
22: use OCP\Files\IMimeTypeDetector;
23: use OCP\Files\IRootFolder;
24: use OCP\Files\ObjectStore\IObjectStoreMultiPartUpload;
25: use OCP\Files\Storage\IChunkedFileWrite;
```

Other uses in file:

```php
151: $response->setStatus(Http::STATUS_CREATED);
261: $response->setStatus($destinationExists ? Http::STATUS_NO_CONTENT : Http::STATUS_CREATED);
```

Rationale: OCP HTTP status constants; domain-free helper, Section 4 utility convention.

### 18. dav -> core : contract

`apps/dav/lib/CalDAV/Reminder/Backend.php:29` -> `OCP\IDBConnection`

```php
26: 	 * @param ITimeFactory $timeFactory
27: 	 */
28: 	public function __construct(
29: 		protected IDBConnection $db,
30: 		protected ITimeFactory $timeFactory,
31: 	) {
32: 	}
33: 
```

Other uses in file:

```php
13: use OCP\IDBConnection;
25: * @param IDBConnection $db
```

Rationale: constructor-injected OCP database connection interface; Q4 (the tables queried are the app's own).

### 19. sharebymail -> core : contract

`apps/sharebymail/lib/ShareByMailProvider.php:70` -> `OCP\Activity\IManager`

```php
67: 		private LoggerInterface $logger,
68: 		private IMailer $mailer,
69: 		private IURLGenerator $urlGenerator,
70: 		private IManager $activityManager,
71: 		private SettingsManager $settingsManager,
72: 		private Defaults $defaults,
73: 		private IHasher $hasher,
74: 		private IEventDispatcher $eventDispatcher,
```

Other uses in file:

```php
14: use OCP\Activity\IManager;
37: use OCP\Share\IManager as IShareManager;
```

Rationale: constructor-injected OCP activity manager interface; Q4.

### 20. settings -> core : contract

`apps/settings/lib/SetupChecks/AppDirsWithDifferentOwner.php:13` -> `OCP\SetupCheck\ISetupCheck`

```php
10: namespace OCA\Settings\SetupChecks;
11: 
12: use OCP\IL10N;
13: use OCP\SetupCheck\ISetupCheck;
14: use OCP\SetupCheck\SetupResult;
15: 
16: class AppDirsWithDifferentOwner implements ISetupCheck {
17: 	public function __construct(
```

Other uses in file:

```php
16: class AppDirsWithDifferentOwner implements ISetupCheck {
```

Rationale: implements an OCP setup-check interface; Q4.
