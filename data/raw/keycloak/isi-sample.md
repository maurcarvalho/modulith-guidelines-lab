# ISI sample: keycloak/keycloak

- Clone URL: https://github.com/keycloak/keycloak.git
- Pinned SHA: 33695405ea86a5741dbe07f406b10a02aacb5a4b
- Clone date: 2026-07-17
- Sampling: two-stage per protocol step 9. Stage 1: module pairs drawn with
  probability proportional to cross-module reference-site weight from
  data/raw/keycloak/graph.json (19,616 sites over 74 module edges); stage 2:
  uniform-random site within the drawn pair; duplicates redrawn. Seed 20260718,
  n=20 (scripts/keycloak_isi_sample.py). All sites are main-source (the graph
  contains no test sites).
- Classification: Khononov four levels. First pass LLM (evaluator agent),
  researcher verification pending: verified_share 0.0.
- Interpretation rule used (logged for cross-examination): a reference is
  **contract** when the consumed type is an integration-designed published
  surface (SPI provider/factory interfaces and their exception/config types,
  representation DTOs in `core`, shared constants in `core`); **model** when the
  consumed type is a shared domain-model abstraction (`KeycloakSession`,
  `RealmModel`, `UserModel`, `ClientModel`, `ModelException`, session/context
  models) or implementation inheritance from another module's model helper;
  **functional** when business behavior of another module is invoked;
  **intrusive** when internals not designed for consumption are reached.
  Keycloak's domain model is itself published as SPI interfaces (server-spi),
  so the contract/model boundary is drawn on the ROLE of the type (extension
  point vs shared domain abstraction), not on its module.

## ISI = contract / total = 9 / 20 = 0.45

Breakdown: contract 9, model 11, functional 0, intrusive 0.

Finding, not a sampling problem: the sample saturates on the two contract-tier
modules (server-spi, server-spi-private receive 15/20 draws, matching their
weight in the graph). Zero functional/intrusive sites is consistent with
compile-enforced Maven boundaries; the model half is Keycloak's shared-kernel
design, where every module programs against the same domain-model interfaces.

## Sites

### 1. ssf -> server-spi | import org.keycloak.models.KeycloakSession | MODEL
`ssf/core/src/main/java/org/keycloak/ssf/subject/SubjectResolver.java`
```java
  35|     public static SubjectResolution resolve(KeycloakSession session, RealmModel realm, SubjectId subjectId) {
  37|         if (subjectId instanceof ComplexSubjectId complex) {
  38|             return resolveComplex(session, realm, complex);
```
Shared domain-model abstractions (session + realm) drive the resolution logic.

### 2. services -> server-spi-private | same-package org.keycloak.cache.LocalCache | CONTRACT
`services/src/main/java/org/keycloak/cache/DefaultAlternativeLookupProvider.java`
```java
  21| public class DefaultAlternativeLookupProvider implements AlternativeLookupProvider {
  24|     private final LocalCache<String, CachedValue> lookupCache;
  26|     DefaultAlternativeLookupProvider(LocalCache<String, CachedValue> lookupCache) {
```
Implements the AlternativeLookupProvider SPI; LocalCache is part of that
internal SPI's published types (same package, split across the two modules).

### 3. server-spi-private -> server-spi | import org.keycloak.models.KeycloakSession | MODEL
`server-spi-private/src/main/java/org/keycloak/protocol/saml/ArtifactResolver.java`
```java
  17|      * @param session KeycloakSession for searching for client corresponding client
  20|      * @throws ArtifactResolverProcessingException When an error occurs during client search
```
Internal SPI interface signature built on the shared domain model.

### 4. integration -> core | import org.keycloak.representations.idm.authorization.ResourceRepresentation | CONTRACT
`integration/admin-client/src/main/java/org/keycloak/admin/client/resource/PolicyResource.java`
```java
  69|     @Path("/resources")
  72|     List<ResourceRepresentation> resources();
```
Admin-client resource consuming a representation DTO: published wire contract.

### 5. federation -> server-spi | import org.keycloak.provider.Provider | CONTRACT
`federation/ldap/src/main/java/org/keycloak/storage/ldap/mappers/LDAPStorageMapper.java`
```java
  37| public interface LDAPStorageMapper extends Provider {
```
Extends the core SPI Provider interface: extension-point contract.

### 6. services -> server-spi-private | import org.keycloak.models.ClientConfigResolver | MODEL
`services/src/main/java/org/keycloak/protocol/saml/SamlClient.java`
```java
  35| public class SamlClient extends ClientConfigResolver {
```
Implementation inheritance from another module's model helper base class.

### 7. federation -> server-spi | import org.keycloak.models.ModelException | MODEL
`federation/ldap/src/main/java/org/keycloak/storage/ldap/mappers/membership/role/RoleMapperConfig.java`
```java
  65|             throw new ModelException("Roles DN is null! Check your configuration");
```
Throws the shared domain-model exception.

### 8. services -> server-spi | import org.keycloak.services.clientpolicy.ClientPolicyException | CONTRACT
`services/src/main/java/org/keycloak/services/clientpolicy/executor/SecureClientUrisPatternExecutor.java`
```java
 127|     public void executeOnEvent(ClientPolicyContext context) throws ClientPolicyException {
```
Client-policy executor SPI: the exception type is part of the extension contract
(lives in server-spi under org.keycloak.services.clientpolicy).

### 9. model -> server-spi | import org.keycloak.models.RoleContainerModel.RoleRemovedEvent | MODEL
`model/jpa/src/main/java/org/keycloak/models/jpa/JpaRealmProviderFactory.java`
```java
  77|         if (event instanceof RoleContainerModel.RoleRemovedEvent) {
  79|             RoleModel role = e.getRole();
```
Reacts to a domain-model event and navigates model interfaces.

### 10. model -> server-spi | import org.keycloak.models.ClientModel | MODEL
`model/storage-private/src/main/java/org/keycloak/migration/migrators/MigrateTo20_0_0.java`
```java
  28|         ClientModel accountClient = realm.getClientByClientId(Constants.ACCOUNT_MANAGEMENT_CLIENT_ID);
  30|             RoleModel viewGroupsRole = accountClient.addRole(AccountRoles.VIEW_GROUPS);
```
Migrator mutates realm/client/role state through the shared model interfaces.

### 11. services -> server-spi-private | same-package org.keycloak.protocol.oidc.grants.OAuth2GrantTypeFactory | CONTRACT
`services/src/main/java/org/keycloak/protocol/oidc/grants/AuthorizationCodeGrantTypeFactory.java`
```java
  30| public class AuthorizationCodeGrantTypeFactory implements OAuth2GrantTypeFactory {
```
Implements an internal SPI factory interface (grant-type extension point).

### 12. services -> server-spi | import org.keycloak.models.RealmModel | MODEL
`services/src/main/java/org/keycloak/services/clientregistration/ClientRegistrationAuth.java`
```java
  67|     private RealmModel realm;
  69|     private ClientInitialAccessModel initialAccessModel;
```
Holds shared domain-model state.

### 13. services -> server-spi | import org.keycloak.sessions.AuthenticationSessionModel | MODEL
`services/src/main/java/org/keycloak/protocol/docker/DockerEndpoint.java`
```java
  40|     private AuthenticationSessionModel authenticationSession;
```
Shared session-model abstraction.

### 14. model -> server-spi-private | import org.keycloak.cluster.ClusterEvent | CONTRACT
`model/infinispan/src/main/java/org/keycloak/models/cache/infinispan/events/InvalidationEvent.java`
```java
  29| public abstract class InvalidationEvent implements ClusterEvent {
```
Implements the cluster-event SPI type designed exactly for this integration.

### 15. federation -> server-spi | import org.keycloak.models.UserModel | MODEL
`federation/ldap/src/main/java/org/keycloak/storage/ldap/mappers/membership/UserRolesRetrieveStrategy.java`
```java
  46|     List<UserModel> getLDAPRoleMembers(RealmModel realm, CommonLDAPGroupMapper roleOrGroupMapper, ...)
```
Strategy interface signatures built on the shared domain model.

### 16. services -> core | import static org.keycloak.OID4VCConstants.CREDENTIAL_CONFIGURATION_ID | CONTRACT
`services/src/main/java/org/keycloak/protocol/oid4vc/issuance/OID4VCAuthorizationDetailsParser.java`
```java
  39|         outDetail.setCredentialConfigurationId((String) inDetail.getCustomData().get(CREDENTIAL_CONFIGURATION_ID));
```
Published protocol constant from the representations module.

### 17. server-spi-private -> server-spi | same-package org.keycloak.services.clientpolicy.ClientPolicyManager | CONTRACT
`server-spi-private/src/main/java/org/keycloak/services/clientpolicy/ClientPolicyManagerFactory.java`
```java
  26| public interface ClientPolicyManagerFactory extends ProviderFactory<ClientPolicyManager> {
```
SPI plumbing: factory typed on the public-SPI ProviderFactory.

### 18. services -> server-spi | import org.keycloak.models.ClientSessionContext | MODEL
`services/src/main/java/org/keycloak/protocol/oidc/tokenexchange/V1TokenExchangeProvider.java`
```java
 320|         ClientSessionContext clientSessionCtx = TokenManager.attachAuthenticationSession(this.session, targetUserSession, authSession);
```
Shared session-context model threaded through token-exchange logic.

### 19. services -> server-spi | import org.keycloak.models.RealmModel | MODEL
`services/src/main/java/org/keycloak/services/resources/admin/ClientScopeEvaluateResource.java`
```java
 102|     private final RealmModel realm;
 103|     private final ClientModel client;
```
Admin REST resource holding shared domain-model state.

### 20. services -> server-spi-private | same-package org.keycloak.services.clientpolicy.condition.AbstractClientPolicyConditionProvider | CONTRACT
`services/src/main/java/org/keycloak/services/clientpolicy/condition/IdentityProviderCondition.java`
```java
  35| public class IdentityProviderCondition extends AbstractClientPolicyConditionProvider<IdentityProviderCondition.Configuration> {
```
Extends the abstract base published by the internal SPI as the intended
extension mechanism for policy conditions.
