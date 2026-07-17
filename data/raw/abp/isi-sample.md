# ISI sample: abpframework/abp

- Repo: abpframework/abp
- Clone URL: https://github.com/abpframework/abp.git
- Pinned SHA: b86ef96606a00ef533ecbf9d3680ca1be4f736b6
- Clone date: 2026-07-17

Design: fixed two-stage sample (protocol §9), n = 10 sites (task-instructed cap),
seed = 42 (scripts/abp_using_sites.py, recorded in commands.sh). Frame = 152
cross-module `using`-directive sites in non-test/host/app/demo module code; module
pairs drawn PPS by site count, then one uniform site per draw. Classification:
Khononov four levels (contract / model / functional / intrusive), LLM (evaluator
agent) first pass; researcher-verified share currently 0.0 (pending; log below is
the verification artifact).

| # | Site (file, using) | Pair | Evidence | Level |
|---|---|---|---|---|
| 1 | modules/identity/src/Volo.Abp.Identity.Application.Contracts/Volo/Abp/Identity/AbpIdentityApplicationContractsModule.cs, `using Volo.Abp.PermissionManagement;` | identity -> permission-management | `[DependsOn(... typeof(AbpPermissionManagementApplicationContractsModule))]`: module composition referencing the other module's published contracts module class | contract |
| 2 | modules/identity/src/Volo.Abp.Identity.Application.Contracts/Volo/Abp/Identity/IIdentityUserLookupAppService.cs, `using Volo.Abp.Users;` | identity -> users | `Task<UserData> FindByIdAsync(Guid id);` UserData is the users module's published integration DTO (implements IUserData) | contract |
| 3 | modules/account/src/Volo.Abp.Account.Application/Volo/Abp/Account/Emailing/IAccountEmailer.cs, `using Volo.Abp.Identity;` | account -> identity | interface signature takes `IdentityUser user`: identity's domain AGGREGATE crosses the account module's own contract | model |
| 4 | modules/identity/src/Volo.Abp.Identity.HttpApi.Client/ClientProxies/Volo/Abp/Identity/Integration/IdentityUserIntegrationClientProxy.Generated.cs, `using Volo.Abp.Users;` | identity -> users | generated integration-service client proxy returning `UserData` DTOs over named remote endpoints | contract |
| 5 | modules/account/src/Volo.Abp.Account.Web/Areas/Account/Controllers/AccountController.cs, `using Volo.Abp.Identity.AspNetCore;` | account -> identity | `SignInManager<IdentityUser>`, `IdentityUserManager`: consumes identity's domain services and entity directly | model |
| 6 | modules/account/src/Volo.Abp.Account.Application/Volo/Abp/Account/AbpAccountApplicationMappers.cs, `using Volo.Abp.Identity;` | account -> identity | `MapperBase<IdentityUser, ProfileDto>`: maps identity's domain entity into own DTO | model |
| 7 | modules/account/src/Volo.Abp.Account.Web/Pages/Account/AccountPageModel.cs, `using Volo.Abp.Identity;` | account -> identity | `SignInManager<IdentityUser>`, `IdentityUserManager`, `IOptions<IdentityOptions>` properties on the shared page base | model |
| 8 | modules/identity/src/Volo.Abp.Identity.Blazor.MudBlazor/Pages/Identity/UserManagement.razor.cs, `using Volo.Abp.PermissionManagement.Blazor.MudBlazor.Components;` | identity -> permission-management | `PermissionManagementModal` published Blazor component consumed via its public API | contract |
| 9 | modules/account/src/Volo.Abp.Account.Web/Pages/Account/Manage.cshtml.cs, `using Volo.Abp.Identity;` | account -> identity | using directive is vestigial in this file (no identity symbol used directly); coupling flows through the `AccountPageModel` base (site 7). Classified with the underlying integration | model |
| 10 | modules/cms-kit/src/Volo.CmsKit.Domain/Volo/CmsKit/Users/CmsUser.cs, `using Volo.Abp.Users;` | cms-kit -> users | `class CmsUser : AggregateRoot<Guid>, IUser, IUpdateUserData` constructed from `IUserData`: implements/consumes the users module's shared user model (designed shared kernel) | model |

## Result

- contract: 4 (sites 1, 2, 4, 8)
- model: 6 (sites 3, 5, 6, 7, 9, 10)
- functional: 0, intrusive: 0
- ISI = 4/10 = 0.4

## Reading (calibration note)

The model-level saturation is ABP's DOCUMENTED integration style, not hidden
erosion: modules integrate same-layer (account.Application -> identity domain
services; cms-kit -> users shared user model), and every referenced project is a
published NuGet package. Where the codebase provides a dedicated integration
surface (user lookup integration service, generated integration client proxies,
contracts-module composition) the sites classify as contract. An ISI of 0.4 on a
reference implementation is an instrument-convention finding: the metric's
contract-level definition penalizes the deliberate shared-domain pattern of the
ABP module ecosystem.
