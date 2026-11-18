# ISI sample: dnnsoftware/Dnn.Platform (held-out replication)

- Clone URL: https://github.com/dnnsoftware/Dnn.Platform.git
- Pinned SHA: cd16387d02cbb224fd187f68efa034b352b09c8d
- Clone date: 2026-07-17
- Measurement date: 2026-11-18
- Design: fixed two-stage draw (module pair with probability proportional to its reference-site weight, then one uniform non-test site within the pair, distinct sites), seed 20261118, produced by `scripts/dnn_graph.py` (`isi_draw` in `data/raw/dnn/graph.json`).
- Frame: 479 cross-module reference sites among the 31 named modules, over 3 module pairs: Connector.Azure->Provider.Folder (1), EditBar->PersonaBar.UI (2), PersonaBar.Extensions->PersonaBar.UI (476). One pair carries 99.4% of the weight, so all 20 draws fall in it; this is the design working as specified, not a sampling fault.
- Classification: decision tree of `analysis/ISI_Classification_Rulebook.md` Section 2, with the Section 4 shared-utility convention. LLM first pass, unverified (`verified_share` 0.0); provisional by construction.
- Result: contract 18, model 2, functional 0, intrusive 0; ISI = 18/20 = 0.9. Utility-convention sites: 3 (all contract under either reading of a constant read).

## Site 1: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Services/SiteSettingsController.cs`, line 1407
- Referenced type: `Dnn.PersonaBar.Library.Constants` (visibility: public; resolved by: qualified; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Constants.cs`)

```csharp
        /// <returns>list entries.</returns>
        [HttpGet]
        [DnnAuthorize(StaticRoles = Constants.AdminsRoleName)]
        public HttpResponseMessage GetListInfo(string listName, int? portalId)
        {
```

- **Level: contract** (degree: connascence of name)
- Rationale: Q4/Sec.4 utility convention: reads a public string constant (role name) of the persona-bar library; domain-free configuration value, primitive only

## Site 2: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Pages/Prompt/Commands/Goto.cs`, line 63
- Referenced type: `Dnn.PersonaBar.Library.Prompt.Models.ConsoleErrorResultModel` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Prompt/Models/ConsoleErrorResultModel.cs`)

```csharp
            if (tab == null)
            {
                return new ConsoleErrorResultModel(this.LocalizeString("Prompt_PageNotFound"));
            }

```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: constructs the prompt framework's result DTO (ConsoleErrorResultModel), an integration-specific model returned to the command host

## Site 3: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Extensions/Dto/Editors/PermissionsDto.cs`, line 19
- Referenced type: `Dnn.PersonaBar.Library.Dto.Permissions` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/DTO/Permissions.cs`)

```csharp

    [JsonObject]
    public class PermissionsDto : Permissions
    {
        /// <summary>Initializes a new instance of the <see cref="PermissionsDto"/> class.</summary>
```

- **Level: model** (degree: connascence of type)
- Rationale: Q3: PermissionsDto inherits the library's abstract Permissions data class, taking its full field set (definitions, role and user permission lists) and protected loading hooks; shares the upstream data structure beyond what the consumer needs (stamp-coupling signature). Borderline with contract (the base lives in a Dto namespace)

## Site 4: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Recyclebin/Prompt/Commands/RestoreModule.cs`, line 45
- Referenced type: `Dnn.PersonaBar.Library.Prompt.Models.ConsoleResultModel` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Prompt/Models/ConsoleResultModel.cs`)

```csharp
            return !restored
                ? new ConsoleErrorResultModel(message)
                : new ConsoleResultModel(
                    string.Format(
                        CultureInfo.CurrentCulture,
```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: constructs ConsoleResultModel, the prompt framework's result DTO

## Site 5: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Sites/SitesController.cs`, line 566
- Referenced type: `Dnn.PersonaBar.Library.Dto.Tabs.NodeCheckedState` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/DTO/Tabs/NodeCheckedState.cs`)

```csharp
                    if (tab.CheckedState == NodeCheckedState.Checked)
                    {
                        checkedState = NodeCheckedState.Checked;
                    }

```

- **Level: contract** (degree: connascence of name)
- Rationale: Q4: reads values of the NodeCheckedState enum from the library Dto.Tabs namespace (integration DTO vocabulary)

## Site 6: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Prompt/Commands/Module/MoveModule.cs`, line 64
- Referenced type: `Dnn.PersonaBar.Library.Controllers.ModulesController` (visibility: public; resolved by: qualified; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Controllers/ModulesController.cs`)

```csharp
            var modules = new List<ModuleInfoModel>();
            KeyValuePair<HttpStatusCode, string> message;
            var movedModule = ModulesControllerLibrary.Instance.CopyModule(
                this.PortalSettings,
                this.ModuleId,
```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: calls the library's public ModulesController service (CopyModule) passing platform-core objects and primitives; no library-internal model crosses the boundary, no duplicated rule

## Site 7: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Common/ControllerBase.cs`, line 18
- Referenced type: `Dnn.PersonaBar.Library.Prompt.Models.ResponseModel` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Prompt/Models/ResponseModel.cs`)

```csharp
        protected HttpResponseMessage OkResponse(string msg, object data = null)
        {
            return this.Request.CreateResponse(HttpStatusCode.OK, new ResponseModel(false, msg, data?.ToString() ?? string.Empty));
        }

```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: constructs ResponseModel (error flag, message, data strings), a dedicated response DTO

## Site 8: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Users/RegisterController.cs`, line 165
- Referenced type: `Dnn.PersonaBar.Library.Constants` (visibility: public; resolved by: qualified; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Constants.cs`)

```csharp
                    throw new RegistrationException(Localization.GetString(
                        "RegistrationInvalidEmailUsed",
                        Library.Constants.SharedResources));
                }
            }
```

- **Level: contract** (degree: connascence of name)
- Rationale: Q4/Sec.4 utility convention: reads a shared localization resource-path constant; domain-free i18n helper value

## Site 9: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Common/ControllerBase.cs`, line 42
- Referenced type: `Dnn.PersonaBar.Library.Prompt.Models.ResponseModel` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Prompt/Models/ResponseModel.cs`)

```csharp
            }

            return this.Request.CreateResponse(HttpStatusCode.BadRequest, new ResponseModel(true, msg, data?.ToString() ?? string.Empty));
        }

```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: constructs ResponseModel, a dedicated response DTO

## Site 10: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Roles/Prompt/Commands/DeleteRole.cs`, line 48
- Referenced type: `Dnn.PersonaBar.Library.Prompt.Models.ConsoleResultModel` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Prompt/Models/ConsoleResultModel.cs`)

```csharp
                var roleName = RolesController.Instance.DeleteRole(this.PortalSettings, this.RoleId, out message);
                return !string.IsNullOrEmpty(roleName)
                    ? new ConsoleResultModel($"{this.LocalizeString("DeleteRole.Message")} '{roleName}' ({this.RoleId})") { Records = 1 }
                    : new ConsoleErrorResultModel(message.Value);
            }
```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: constructs ConsoleResultModel, the prompt framework's result DTO

## Site 11: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/MenuControllers/AdminLogsMenuController.cs`, line 13
- Referenced type: `Dnn.PersonaBar.Library.Controllers.IMenuItemController` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Controllers/IMenuItemController.cs`)

```csharp

    /// <summary>Controls the admin logs menu.</summary>
    public class AdminLogsMenuController : IMenuItemController
    {
        /// <inheritdoc />
```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: implements IMenuItemController, the library's published extension-point interface

## Site 12: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Users/Prompt/Commands/ResetPassword.cs`, line 77
- Referenced type: `Dnn.PersonaBar.Library.Prompt.Models.ConsoleErrorResultModel` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Prompt/Models/ConsoleErrorResultModel.cs`)

```csharp
            return success
                ? new ConsoleResultModel(this.LocalizeString("Prompt_PasswordReset") + (this.Notify ? this.LocalizeString("Prompt_EmailSent") : string.Empty)) { Records = 1 }
                : new ConsoleErrorResultModel(this.LocalizeString("OptionUnavailable"));
        }
    }
```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: constructs ConsoleErrorResultModel, the prompt framework's result DTO

## Site 13: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Prompt/Commands/Client/Clh.cs`, line 18
- Referenced type: `Dnn.PersonaBar.Library.Prompt.IConsoleCommand` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Prompt/IConsoleCommand.cs`)

```csharp
    [ConsoleCommand("clh", Constants.GeneralCategory, "Prompt_ClearHistory_Description")]

    public class Clh : IConsoleCommand
    {
        /// <inheritdoc />
```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: implements IConsoleCommand, the library's published command interface

## Site 14: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Prompt/Commands/Portal/GetPortal.cs`, line 18
- Referenced type: `Dnn.PersonaBar.Library.Prompt.ConsoleCommandBase` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Prompt/ConsoleCommandBase.cs`)

```csharp

    [ConsoleCommand("get-portal", Constants.PortalCategory, "Prompt_GetPortal_Description")]
    public class GetPortal : ConsoleCommandBase
    {
        [FlagParameter("id", "Prompt_GetPortal_FlagId", "Integer")]
```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: extends ConsoleCommandBase, the library's published extension base class for prompt commands (an SPI, not a domain model); no shared business rule

## Site 15: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/TaskScheduler/Prompt/Commands/GetTask.cs`, line 40
- Referenced type: `Dnn.PersonaBar.Library.Prompt.Models.ConsoleResultModel` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Prompt/Models/ConsoleResultModel.cs`)

```csharp

        /// <inheritdoc />
        public override ConsoleResultModel Run()
        {
            try
```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: overrides Run() returning ConsoleResultModel, the SPI's result DTO

## Site 16: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Services/SiteSettingsController.cs`, line 2191
- Referenced type: `Dnn.PersonaBar.Library.Constants` (visibility: public; resolved by: qualified; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Constants.cs`)

```csharp
        [HttpPost]
        [ValidateAntiForgeryToken]
        [DnnAuthorize(StaticRoles = Constants.AdminsRoleName)]
        public HttpResponseMessage UpdateIgnoreWords(UpdateIgnoreWordsRequest request)
        {
```

- **Level: contract** (degree: connascence of name)
- Rationale: Q4/Sec.4 utility convention: reads a public string constant (role name) through a using alias; primitive only

## Site 17: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Prompt/Commands/Host/GetHost.cs`, line 46
- Referenced type: `Dnn.PersonaBar.Library.Prompt.Models.ConsoleResultModel` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Prompt/Models/ConsoleResultModel.cs`)

```csharp

        /// <inheritdoc />
        public override ConsoleResultModel Run()
        {
            var lst = new List<HostModel>();
```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: overrides Run() returning ConsoleResultModel, the SPI's result DTO

## Site 18: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Users/UserValidator.cs`, line 77
- Referenced type: `Dnn.PersonaBar.Library.Prompt.Models.ConsoleErrorResultModel` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Prompt/Models/ConsoleErrorResultModel.cs`)

```csharp
            }

            return userInfo == null ? new ConsoleErrorResultModel(response.Value) : null;
        }
    }
```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: constructs ConsoleErrorResultModel, the prompt framework's result DTO

## Site 19: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/MenuControllers/PromptMenuController.cs`, line 29
- Referenced type: `Dnn.PersonaBar.Library.Model.MenuItem` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Model/MenuItem.cs`)

```csharp

        /// <inheritdoc />
        public IDictionary<string, object> GetSettings(MenuItem menuItem)
        {
            return null;
```

- **Level: model** (degree: connascence of type)
- Rationale: Q3: the extension-point method receives MenuItem, the library's persistence-hydrated menu entity (IHydratable, filled from the data reader, with repository lookups), i.e. the upstream's internal model exposed as the interface parameter

## Site 20: PersonaBar.Extensions -> PersonaBar.UI

- File: `Dnn.AdminExperience/Dnn.PersonaBar.Extensions/Components/Seo/ExtensionMenuController.cs`, line 13
- Referenced type: `Dnn.PersonaBar.Library.Controllers.IMenuItemController` (visibility: public; resolved by: using; defined in `Dnn.AdminExperience/Library/Dnn.PersonaBar.Library/Controllers/IMenuItemController.cs`)

```csharp
    using DotNetNuke.Entities.Users;

    public class ExtensionMenuController : IMenuItemController
    {
        /// <inheritdoc />
```

- **Level: contract** (degree: connascence of type)
- Rationale: Q4: implements IMenuItemController, the library's published extension-point interface
