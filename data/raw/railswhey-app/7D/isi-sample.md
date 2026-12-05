# ISI sample: railswhey/app, stage 7D

- Clone URL: https://github.com/railswhey/app
- Pinned SHA: 8729e33504c722ffb4dd73cb40bcbb66faf87356 (branch `7D-shared-kernel`)
- Clone date: 2026-12-05
- Group: D (supplementary staged reference)
- Design: fixed two-stage (protocol step 9). Module pair drawn with probability
  proportional to its remaining cross-module reference-site count, then one
  uniform-random site within the pair, without replacement; seed 42; pool =
  108 sites between named modules (residual excluded);
  20 drawn. Command: `python3.13 scripts/railswhey_isi.py 7D`.
- Pair weights: account->abstract 4, api->account 3, api->application 8, api->user 3, api->workspace 1, application->account 10, application->user 13, application->workspace 11, web->account 8, web->application 8, web->user 17, web->workspace 16, workspace->abstract 6
- Classification: four integration-strength levels per
  analysis/ISI_Classification_Rulebook.md, assisted first pass, every snippet
  read in full; researcher verification pending (verified_share 0.0).
- Judgment rules logged:
  - Direct ActiveRecord use of another module's persisted class (new, find_by, create!, scopes, raw SQL joins on its tables) and references to its vocabulary constants or type patterns are MODEL (rulebook Q3).
  - Calls that hand a persisted record of one module to a service object of another are MODEL (stamp-coupling signature).
  - Inheritance from an intended-for-subclassing base class is FUNCTIONAL (same rule as the other Rails references in this study).
  - A cross-module call made inside a transaction block that must commit or roll back together with the caller's own steps is FUNCTIONAL, transactional (rulebook Q2).
  - A public call passing primitive values only, or construction of an application-layer bridge object that wraps rather than mirrors the domain record, is CONTRACT (rulebook Q4, Q4a).
  - Utility-function convention (rulebook section 4, adopted 2026-10-03) checked: no sampled site is a call into a domain-free helper. The reference's helpers (UUID, Persona, Orchestrator) sit in the unnamespaced residual, which is outside the sampling pool, so the convention changes no label here.

Result: contract 2, model 15, functional 3, intrusive 0; ISI = 0.1.

## Sites

### 1. web -> user: model
`engines/web/app/controllers/web/user/passwords_controller.rb:8` (reference `User`, defined in `app/models/user.rb`)
```ruby
5:   before_action :set_user_by_token, only: %i[edit update]
6: 
7:   def new
8:     @user = ::User.new
9: 
10:     render :new
11:   end
```
Controller instantiates the User record directly for the form: **model**.

### 2. web -> user: model
`engines/web/app/helpers/web/users_helper.rb:7` (reference `User::Notification::INVITES`, defined in `app/models/user/notification.rb`)
```ruby
4:   module UsersHelper
5:     def notification_filter_links(unread_count:, filter:)
6:       unread = ::User::Notification::UNREAD
7:       invites = ::User::Notification::INVITES
8:       transfers = ::User::Notification::TRANSFERS
9: 
10:       safe_join([
```
Helper reads the notification vocabulary constant of the user context: **model**.

### 3. application -> account: functional
`app/jobs/account/accept_invitation_process.rb:31` (reference `Account::Person::Add`, defined in `app/models/account/person/add.rb`)
```ruby
28:       Account.transaction do
29:         invitation.accept!
30: 
31:         self.person = Account::Person::Add.new(account:).call(uuid:, email:, username:)
32:       end
33:     end
34: 
```
Process manager calls Account::Person::Add inside Account.transaction together with invitation.accept!; steps commit or roll back as one unit: **functional**.

### 4. web -> user: model
`engines/web/app/helpers/web/users_helper.rb:51` (reference `User::Notification::INVITATION_RECEIVED`, defined in `app/models/user/notification.rb`)
```ruby
48:       case [ notification.action, notification.notifiable ]
49:       in [ ::User::Notification::TRANSFER_REQUESTED, ::Workspace::List::Transfer => transfer ]
50:         account_transfers_response_path(token: transfer.token)
51:       in [ ::User::Notification::INVITATION_RECEIVED, ::Account::Invitation => invitation ]
52:         account_invitations_acceptance_path(token: invitation.token)
53:       else
54:         nil
```
Pattern match on the user context's action constant and on persisted types: **model**.

### 5. web -> account: model
`engines/web/app/helpers/web/users_helper.rb:40` (reference `Account::Invitation`, defined in `app/models/account/invitation.rb`)
```ruby
37:         "Your transfer of \"#{transfer.list.name}\" was rejected"
38:       in [ ::User::Notification::INVITATION_RECEIVED, ::Account::Invitation => invitation ]
39:         "You've been invited to join #{invitation.account.name}"
40:       in [ ::User::Notification::INVITATION_ACCEPTED, ::Account::Invitation => invitation ]
41:         "#{invitation.email} accepted your invitation"
42:       else
43:         notification.action.humanize
```
Type pattern on the persisted Account::Invitation, then field access: **model**.

### 6. account -> abstract: functional
`app/models/account.rb:3` (reference `Abstract::Account`, defined in `app/models/abstract/account.rb`)
```ruby
1: # frozen_string_literal: true
2: 
3: class Account < Abstract::Account
4:   has_many :memberships,  dependent: :destroy
5:   has_many :people,       through: :memberships, source: :person
6:   has_many :invitations,  dependent: :destroy
```
Account inherits the per-database abstract record class (intended extension point): **functional**.

### 7. application -> account: model
`app/models/current/resolver.rb:34` (reference `Account::Person`, defined in `app/models/account/person.rb`)
```ruby
31:   private
32: 
33:   def person_and_account(id:, user:)
34:     person = Account::Person.find_by(uuid: user.uuid)
35: 
36:     return unless person
37: 
```
Application bridge queries Account::Person through ActiveRecord: **model**.

### 8. web -> application: model
`engines/web/app/controllers/web/task/list/transfers_controller.rb:14` (reference `User::RequestListTransferProcess`, defined in `app/jobs/user/request_list_transfer_process.rb`)
```ruby
11:   end
12: 
13:   def create
14:     case ::User::RequestListTransferProcess.perform_now(
15:       list: @transfer_task_list,
16:       from_workspace: current.workspace.record,
17:       initiated_by: current.workspace.member,
```
Controller invokes the process manager and hands it persisted records (list, workspace, member): **model**.

### 9. web -> user: model
`engines/web/app/helpers/web/users_helper.rb:38` (reference `User::Notification::INVITATION_RECEIVED`, defined in `app/models/user/notification.rb`)
```ruby
35:         "Your transfer of \"#{transfer.list.name}\" was accepted"
36:       in [ ::User::Notification::TRANSFER_REJECTED, ::Workspace::List::Transfer => transfer ]
37:         "Your transfer of \"#{transfer.list.name}\" was rejected"
38:       in [ ::User::Notification::INVITATION_RECEIVED, ::Account::Invitation => invitation ]
39:         "You've been invited to join #{invitation.account.name}"
40:       in [ ::User::Notification::INVITATION_ACCEPTED, ::Account::Invitation => invitation ]
41:         "#{invitation.email} accepted your invitation"
```
Pattern match on the user context's action constant and on persisted types: **model**.

### 10. web -> account: model
`engines/web/app/controllers/web/account/invitations_controller.rb:13` (reference `Account::Invitation`, defined in `app/models/account/invitation.rb`)
```ruby
10:   end
11: 
12:   def new
13:     @invitation = ::Account::Invitation.new
14: 
15:     render :new
16:   end
```
Controller instantiates the persisted Account::Invitation: **model**.

### 11. application -> workspace: model
`app/jobs/user/request_list_transfer_process.rb:34` (reference `Workspace::List::Transfer`, defined in `app/models/workspace/list/transfer.rb`)
```ruby
31:     def create_transfer(list:, from_workspace:, initiated_by:)
32:       to_workspace = ::Workspace.find_by(uuid: account.uuid)
33: 
34:       self.transfer = Workspace::List::Transfer.create!(list:, initiated_by:, from_workspace:, to_workspace:)
35:     end
36: 
37:     def notify_recipient
```
Process manager creates the persisted transfer record directly: **model**.

### 12. web -> workspace: model
`engines/web/app/controllers/web/account/transfers/responses_controller.rb:43` (reference `Workspace::List::Transfer`, defined in `app/models/workspace/list/transfer.rb`)
```ruby
40:   private
41: 
42:   def load_transfer!
43:     @transfer     = ::Workspace::List::Transfer.find_by!(token: params[:token])
44:     @from_account = ::Account.find_by(uuid: @transfer.from_workspace.uuid)
45:     @to_account   = ::Account.find_by(uuid: @transfer.to_workspace.uuid)
46:   end
```
Controller queries the persisted transfer record: **model**.

### 13. web -> user: model
`engines/web/app/controllers/web/user/registrations_controller.rb:8` (reference `User`, defined in `app/models/user.rb`)
```ruby
5:   before_action :authenticate_user!, only: %i[destroy]
6: 
7:   def new
8:     @user = ::User.new
9: 
10:     render :new
11:   end
```
Controller instantiates the User record directly for the form: **model**.

### 14. web -> user: model
`engines/web/app/helpers/web/users_helper.rb:6` (reference `User::Notification::UNREAD`, defined in `app/models/user/notification.rb`)
```ruby
3: module Web
4:   module UsersHelper
5:     def notification_filter_links(unread_count:, filter:)
6:       unread = ::User::Notification::UNREAD
7:       invites = ::User::Notification::INVITES
8:       transfers = ::User::Notification::TRANSFERS
9: 
```
Helper reads the notification vocabulary constant of the user context: **model**.

### 15. application -> user: model
`app/jobs/account/dispatch_invitation_process.rb:35` (reference `User::Notification::Delivery`, defined in `app/models/user/notification/delivery.rb`)
```ruby
32: 
33:     def notify_invitee(email:)
34:       User.find_by(email:)&.then do |user|
35:         self.notification = User::Notification::Delivery.new(invitation).invitation_received(to: user)
36:       end
37:     end
38: 
```
Process manager hands the invitation record to the user context's delivery object: **model**.

### 16. workspace -> abstract: functional
`app/models/workspace/list.rb:3` (reference `Abstract::Workspace`, defined in `app/models/abstract/workspace.rb`)
```ruby
1: # frozen_string_literal: true
2: 
3: class Workspace::List < Abstract::Workspace
4:   belongs_to :workspace
5: 
6:   has_many :tasks, foreign_key: :workspace_list_id, dependent: :destroy, class_name: "Workspace::Task"
```
Workspace::List inherits the per-database abstract record class (intended extension point): **functional**.

### 17. api -> application: contract
`engines/api/app/models/api/current.rb:18` (reference `Current::Resolver`, defined in `app/models/current/resolver.rb`)
```ruby
15:   def authorize!(user_token: nil, task_list_id: nil)
16:     reset
17: 
18:     self.context = ::Current::Resolver.call(user_token:, account_id: nil)
19:     self.scope   = ::Current::Scope.new(workspace: context.workspace, task_list_id:)
20:   end
21: end
```
Engine calls the request bridge with primitive values only (token, id): **contract**.

### 18. api -> application: contract
`engines/api/app/models/api/current.rb:19` (reference `Current::Scope`, defined in `app/models/current/scope.rb`)
```ruby
16:     reset
17: 
18:     self.context = ::Current::Resolver.call(user_token:, account_id: nil)
19:     self.scope   = ::Current::Scope.new(workspace: context.workspace, task_list_id:)
20:   end
21: end
```
Engine builds the application-layer scope object, a bridge model that wraps the workspace rather than exposing the record: **contract**.

### 19. application -> user: model
`app/jobs/user/request_list_transfer_process.rb:38` (reference `User::Notification::Delivery`, defined in `app/models/user/notification/delivery.rb`)
```ruby
35:     end
36: 
37:     def notify_recipient
38:       self.notification = User::Notification::Delivery.new(transfer).transfer_requested(to: to_user)
39:     end
40: 
41:     def send_transfer_email
```
Process manager hands the transfer record to the user context's delivery object: **model**.

### 20. web -> workspace: model
`engines/web/app/helpers/web/users_helper.rb:32` (reference `Workspace::List::Transfer`, defined in `app/models/workspace/list/transfer.rb`)
```ruby
29: 
30:     def notification_message(notification)
31:       case [ notification.action, notification.notifiable ]
32:       in [ ::User::Notification::TRANSFER_REQUESTED, ::Workspace::List::Transfer => transfer ]
33:         "#{transfer.initiated_by.username} wants to transfer list \"#{transfer.list.name}\" to you"
34:       in [ ::User::Notification::TRANSFER_ACCEPTED, ::Workspace::List::Transfer => transfer ]
35:         "Your transfer of \"#{transfer.list.name}\" was accepted"
```
Type pattern on the persisted transfer record, then association traversal: **model**.
