# ISI sample: railswhey/app, stage 6G

- Clone URL: https://github.com/railswhey/app
- Pinned SHA: b6a65c7af351ce2db2668bd4bc5fa65f9e9a7003 (branch `6G-named-orchestrations`)
- Clone date: 2026-12-05
- Group: D (supplementary staged reference)
- Design: fixed two-stage (protocol step 9). Module pair drawn with probability
  proportional to its remaining cross-module reference-site count, then one
  uniform-random site within the pair, without replacement; seed 42; pool =
  49 sites between named modules (residual excluded);
  20 drawn. Command: `python3.13 scripts/railswhey_isi.py 6G`.
- Pair weights: account->task 6, account->user 6, api->account 2, api->task 4, api->user 5, task->user 4, user->account 1, web->account 3, web->task 9, web->user 9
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

Result: contract 1, model 18, functional 1, intrusive 0; ISI = 0.05.

## Sites

### 1. web -> task: model
`app/controllers/web/account/transfers/responses_controller.rb:6` (reference `Task::List::Transfer`, defined in `app/models/task/list/transfer.rb`)
```ruby
3: class Web::Account::Transfers::ResponsesController < Web::BaseController
4:   def show
5:     current_member!
6:     @transfer = Task::List::Transfer.find_by!(token: params[:token])
7: 
8:     render :show
9:   rescue ActiveRecord::RecordNotFound
```
Controller queries the persisted transfer record: **model**.

### 2. web -> task: model
`app/controllers/web/task/item/base_controller.rb:27` (reference `Task::INCOMPLETE`, defined in `app/models/task.rb`)
```ruby
24:     return task_item_assignments_url if params[:return_to] == "task_item_assignments"
25:     case params[:filter]
26:     when Task::COMPLETED  then task_items_url(filter: Task::COMPLETED)
27:     when Task::INCOMPLETE then task_items_url(filter: Task::INCOMPLETE)
28:     when "show" then task_item_url(@task_item)
29:     else task_items_url
30:     end
```
Controller branches on the task status vocabulary constant: **model**.

### 3. account -> user: model
`app/models/account/member/authorization.rb:44` (reference `User`, defined in `app/models/user.rb`)
```ruby
41:     membership_assignment = sanitize_sql_for_assignment([ "account_id = ?", member.account_id ]) if member.account_id
42:     memberships_condition = "AND account_memberships.#{membership_assignment}" if membership_assignment
43: 
44:     User
45:       .joins("LEFT JOIN account_memberships ON users.id = account_memberships.user_id #{memberships_condition}")
46:       .joins("LEFT JOIN task_lists ON task_lists.account_id = account_memberships.account_id AND #{task_lists_condition}")
47:   end
```
Account authorization builds raw SQL joins over the users and task_lists tables; table-level knowledge of another namespace's persisted model: **model**.

### 4. account -> task: model
`app/models/account/search.rb:24` (reference `Task::Comment`, defined in `app/models/task/comment.rb`)
```ruby
21:     Results.new(
22:       task_lists: account.task_lists.search(query).limit(10),
23:       task_items: account.task_items.search(query).includes(:list).order(created_at: :desc).limit(20),
24:       comments:   Task::Comment.for_account(account).search(query).includes(:user, :commentable).order(created_at: :desc).limit(10)
25:     )
26:   end
27: end
```
Account search composes scopes and eager loads on the persisted Task::Comment: **model**.

### 5. web -> user: contract
`app/controllers/web/user/passwords_controller.rb:14` (reference `User::PasswordReset`, defined in `app/models/user/password_reset.rb`)
```ruby
11:   end
12: 
13:   def create
14:     User::PasswordReset.request(email: params.require(:user).require(:email))
15: 
16:     redirect_to new_user_session_path, notice: "Check your email to reset your password."
17:   end
```
Public call passing a primitive value only (email): **contract**.

### 6. user -> account: functional
`app/models/user/registration.rb:19` (reference `Account::Workspace`, defined in `app/models/account/workspace.rb`)
```ruby
16:       user
17:         .tap(&:save!)
18:         .tap(&:create_token!)
19:         .then { Account::Workspace.for!(it) }
20:     end
21: 
22:     UserMailer.with(user:, token: user.generate_token_for(:email_confirmation))
```
User registration calls Account::Workspace.for! inside user.transaction; steps commit or roll back as one unit: **functional**.

### 7. account -> task: model
`app/models/account/member.rb:61` (reference `Task::Item`, defined in `app/models/task/item.rb`)
```ruby
58:   end
59: 
60:   def task_items
61:     task_list&.items || Task::Item.none
62:   end
63: 
64:   def owner_or_admin?
```
Account member returns the persisted Task::Item relation: **model**.

### 8. api -> account: model
`app/controllers/api/v1/account/invitations/acceptances_controller.rb:10` (reference `Account::Invitation`, defined in `app/models/account/invitation.rb`)
```ruby
7: 
8:   def show
9:     current_member!
10:     @invitation = Account::Invitation.find_by!(token: params[:token])
11: 
12:     if @invitation.accepted?
13:       render_json_with_failure(status: :unprocessable_entity, message: "This invitation has already been accepted.")
```
Controller queries the persisted invitation record: **model**.

### 9. web -> account: model
`app/controllers/web/account/invitations_controller.rb:15` (reference `Account::Invitation`, defined in `app/models/account/invitation.rb`)
```ruby
12:   def new
13:     guard_owner_or_admin! or return
14:     @account = Current.account
15:     @invitation = Account::Invitation.new
16: 
17:     render :new
18:   end
```
Controller instantiates the persisted invitation record: **model**.

### 10. web -> task: model
`app/controllers/web/task/list/transfers_controller.rb:9` (reference `Task::List::Transfer`, defined in `app/models/task/list/transfer.rb`)
```ruby
6:   def new
7:     set_transfer_task_list! or return
8:     guard_transfer_owner_or_admin! or return
9:     @transfer = Task::List::Transfer.new
10: 
11:     render :new
12:   end
```
Controller instantiates the persisted transfer record: **model**.

### 11. api -> user: model
`app/controllers/api/v1/user/registrations_controller.rb:17` (reference `User::Registration`, defined in `app/models/user/registration.rb`)
```ruby
14:   end
15: 
16:   def destroy
17:     User::Registration.new(Current.user).destroy
18: 
19:     head :no_content
20:   end
```
Controller hands the persisted user record to the registration object: **model**.

### 12. web -> account: model
`app/controllers/web/account/invitations/acceptances_controller.rb:6` (reference `Account::Invitation`, defined in `app/models/account/invitation.rb`)
```ruby
3: class Web::Account::Invitations::AcceptancesController < Web::BaseController
4:   def show
5:     current_member!
6:     @invitation = Account::Invitation.find_by!(token: params[:token])
7: 
8:     if @invitation.accepted?
9:       redirect_to new_user_session_path, notice: "This invitation has already been accepted."
```
Controller queries the persisted invitation record: **model**.

### 13. web -> task: model
`app/controllers/web/task/item/base_controller.rb:26` (reference `Task::COMPLETED`, defined in `app/models/task.rb`)
```ruby
23:   def next_location
24:     return task_item_assignments_url if params[:return_to] == "task_item_assignments"
25:     case params[:filter]
26:     when Task::COMPLETED  then task_items_url(filter: Task::COMPLETED)
27:     when Task::INCOMPLETE then task_items_url(filter: Task::INCOMPLETE)
28:     when "show" then task_item_url(@task_item)
29:     else task_items_url
```
Controller branches on the task status vocabulary constant: **model**.

### 14. web -> task: model
`app/controllers/web/task/item/base_controller.rb:27` (reference `Task::INCOMPLETE`, defined in `app/models/task.rb`)
```ruby
24:     return task_item_assignments_url if params[:return_to] == "task_item_assignments"
25:     case params[:filter]
26:     when Task::COMPLETED  then task_items_url(filter: Task::COMPLETED)
27:     when Task::INCOMPLETE then task_items_url(filter: Task::INCOMPLETE)
28:     when "show" then task_item_url(@task_item)
29:     else task_items_url
30:     end
```
Controller branches on the task status vocabulary constant: **model**.

### 15. api -> account: model
`app/controllers/api/v1/account/invitations/acceptances_controller.rb:27` (reference `Account::Invitation`, defined in `app/models/account/invitation.rb`)
```ruby
24: 
25:   def update
26:     current_member!
27:     @invitation = Account::Invitation.find_by!(token: params[:token])
28: 
29:     if @invitation.accepted?
30:       render_json_with_failure(status: :unprocessable_entity, message: "Already accepted.")
```
Controller queries the persisted invitation record: **model**.

### 16. web -> user: model
`app/controllers/web/user/sessions_controller.rb:8` (reference `User`, defined in `app/models/user.rb`)
```ruby
5:   before_action :authenticate_user!, only: %i[destroy]
6: 
7:   def new
8:     @user = User.new
9: 
10:     render :new
11:   end
```
Controller instantiates the User record directly for the form: **model**.

### 17. account -> task: model
`app/models/account/search.rb:13` (reference `Task::Comment`, defined in `app/models/task/comment.rb`)
```ruby
10:   end
11: 
12:   def empty
13:     Results.new(task_lists: Task::List.none, task_items: Task::Item.none, comments: Task::Comment.none)
14:   end
15: 
16:   def by(query)
```
Account search returns empty relations of three persisted task classes: **model**.

### 18. account -> user: model
`app/models/account/invitation/lifecycle.rb:30` (reference `User::Notification::Delivery`, defined in `app/models/user/notification/delivery.rb`)
```ruby
27: 
28:       invitation.update_column(:accepted_at, Time.current)
29: 
30:       User::Notification::Delivery.new(invitation).invitation_accepted
31:     end
32: 
33:     true
```
Invitation lifecycle hands the invitation record to the user namespace's delivery object: **model**.

### 19. task -> user: model
`app/models/task/list/transfer.rb:16` (reference `User`, defined in `app/models/user.rb`)
```ruby
13:   def self.resolve_recipient(email)
14:     email = email.to_s.strip.downcase
15: 
16:     user = User.find_by(email:)
17: 
18:     return [ nil, "No user found with that email." ] unless user
19:     return [ nil, "Target user has no account." ] unless user.account
```
Task transfer queries the persisted User record and traverses its account association: **model**.

### 20. web -> task: model
`app/controllers/web/account/transfers/responses_controller.rb:15` (reference `Task::List::Transfer`, defined in `app/models/task/list/transfer.rb`)
```ruby
12: 
13:   def update
14:     current_member!
15:     @transfer = Task::List::Transfer.find_by!(token: params[:token])
16: 
17:     unless Current.user
18:       redirect_to new_user_session_path(return_to: account_transfers_response_path(token: @transfer.token)),
```
Controller queries the persisted transfer record: **model**.
