# Phase 1: full analyzer output for five corpus specs

Generated from the corpus on 25 Dec 2026. The rewrite is left out because Phase 2 replaces it.

## Order refunds (Good, prose)

```text
Support agents can refund a paid order within 30 days of purchase. Only support agents and store admins can issue refunds; other roles receive a 403 error. The refund amount must not exceed the order total. If the payment provider times out, the system retries 3 times and then shows an error. A refunded order moves to the refunded status and cannot be refunded again. Every refund is written to the audit log with the agent ID and the timestamp.
```

**100/100, compiles.** This spec is clear enough to build and test.

Read as: support agent → refund → paid order

### Issues (0)

None.

### Worth checking, not scored (0)

None.

### Acceptance tests

| | Given | When | Then |
|---|---|---|---|
| T1 | a support agent | the support agent tries to refund a paid order within 30 days of purchase | the paid order is refunded |
| T2 | a support agent, after the time limit "within 30 days of purchase" has passed | the support agent tries to refund the paid order | the request is refused because the time limit has passed |
| T3 | a support agent | the support agent tries to issue the refund | the refund is issued |
| T4 | someone who is not a support agent or store admin | they try to issue the refund | the request is refused and the refund is not issued |
| T5 | someone who is not a support agent or store admin | they try to issue the refund | other roles receive a 403 error |
| T6 | a refund amount that breaks the rule "The refund amount must not exceed the order total" | the support agent tries to refund the paid order | it is refused with a message that names the rule |
| T7 | a support agent | the payment provider times out | the system retries 3 times and the system shows an error |
| T8 | a support agent | the support agent has refunded the paid order | a refunded order moves to the refunded status |
| T9 | anyone, whatever their role | they try to refund the refunded order again | the request is refused and the refunded order is not refunded |
| T10 | a support agent | the support agent has refunded the paid order | every refund is written to the audit log with the agent ID and the timestamp |

### Traceability

| Requirement | Tests | Open questions |
|---|---|---|
| R1: Support agents can refund a paid order within 30 days of purchase. | T1, T2 |  |
| R2: Only support agents and store admins can issue refunds; other roles receive a 403 error. | T3, T4, T5 |  |
| R3: The refund amount must not exceed the order total. | T6 |  |
| R4: If the payment provider times out, the system retries 3 times and then shows an error. | T7 |  |
| R5: A refunded order moves to the refunded status and cannot be refunded again. | T8, T9 |  |
| R6: Every refund is written to the audit log with the agent ID and the timestamp. | T10 |  |

## Workspace invitations (Good, with headings and bullets)

```text
# Workspace invitations

Admins can:
- invite people by email address
- cancel a pending invitation

Rules:
- Only admins can send or cancel invitations; other members see a 403 error.
- An invitation expires after 7 days.
- An email address can have only one pending invitation per workspace. A duplicate is rejected with a message.
- If the email bounces, the invitation is marked as failed and the admin can resend it.
- Admins can send at most 50 invitations per day.
- Every invitation and cancellation is logged.
```

**100/100, compiles.** This spec is clear enough to build and test.

Read as: admin → invite → people

### Issues (0)

None.

### Worth checking, not scored (0)

None.

### Acceptance tests

| | Given | When | Then |
|---|---|---|---|
| T1 | an admin | the admin tries to invite the people by email address | the people are invited |
| T2 | an admin | the admin tries to cancel a pending invitation | the pending invitation is cancelled |
| T3 | an admin | the admin tries to send the invitation | the invitation is sent |
| T4 | someone who is not an admin | they try to send the invitation | the request is refused and the invitation is not sent |
| T5 | an admin | the admin tries to cancel the invitation | the invitation is cancelled |
| T6 | someone who is not an admin | they try to cancel the invitation | the request is refused and the invitation is not cancelled |
| T7 | someone who is not an admin | they try to cancel the invitation | other members see a 403 error |
| T8 | an invitation | 7 days have passed | an invitation expires after 7 days |
| T9 | an admin | the admin has invited the people | an email address can have only one pending invitation per workspace |
| T10 | an admin | the admin has invited the people | a duplicate is rejected with a message |
| T11 | an admin | the email bounces | the invitation is marked as failed |
| T12 | an admin, and the email bounces | the admin tries to resend the invitation | the invitation is resent |
| T13 | an admin | the admin tries to send 50 invitations per day | the invitations are sent |
| T14 | an admin | the admin tries to send 51 invitations per day | the request is refused because the limit is 50 invitations per day |
| T15 | an admin | the admin has invited the people | every invitation and cancellation is logged |

### Traceability

| Requirement | Tests | Open questions |
|---|---|---|
| R1: invite people by email address | T1 |  |
| R2: cancel a pending invitation | T2 |  |
| R3: Only admins can send or cancel invitations; other members see a 403 error. | T3, T4, T5, T6, T7 |  |
| R4: An invitation expires after 7 days. | T8 |  |
| R5: An email address can have only one pending invitation per workspace. | T9 |  |
| R6: A duplicate is rejected with a message. | T10 |  |
| R7: If the email bounces, the invitation is marked as failed and the admin can resend it. | T11, T12 |  |
| R8: Admins can send at most 50 invitations per day. | T13, T14 |  |
| R9: Every invitation and cancellation is logged. | T15 |  |

## Transfer workspace ownership (Bad, prose)

```text
Workspace admins can transfer ownership to another member. The current owner should confirm the transfer and the new owner gets notified. The transfer should be simple and safe.
```

**45/100, does not compile.** This spec is not ready to build. It has 1 serious gap about the workspace ownership.

Read as: workspace admin → transfer → workspace ownership

### Issues (4)

- **critical: Receiving party consent is unspecified**
  > Workspace admins can transfer ownership to another member.

  - Why: Someone can be handed ownership or control without the spec saying whether they must accept first.
  - Fix: Say whether the receiving person must accept or decline before the change takes effect, and what happens if they do nothing.
  - Question: Does the receiving person need to accept before ownership or access changes?
- **medium: Failure behavior is not specified**
  > Workspace admins can transfer ownership to another member.

  - Why: Only the successful path is described. Nothing says what happens when it does not work.
  - Fix: Say what people see when the action fails, whether it is retried, and what state is left behind.
  - Question: What should happen if someone tries to transfer the ownership and it fails?
- **medium: Security and abuse controls are unstated**
  > Workspace admins can transfer ownership to another member.

  - Why: Letting people transfer the ownership is sensitive, but nothing says it is logged or limited.
  - Fix: Say what is written to an audit log and whether the action is rate limited.
  - Question: How would you find out who transferred the ownership, or stop someone misusing it?
- **medium: Unverifiable language needs a measurable target**
  > The transfer should be simple and safe.

  - Why: 'simple' and 'safe' cannot be tested without a number or something a person can observe.
  - Fix: Replace the wording with a limit, a time or a result that can be checked.
  - Question: What exactly would count as simple and safe here?

### Worth checking, not scored (0)

None.

### Acceptance tests

| | Given | When | Then |
|---|---|---|---|
| T1 | a workspace admin | the workspace admin tries to transfer the ownership to another member | the ownership is transferred |
| T2 | an owner | the owner tries to confirm the transfer | the transfer is confirmed |
| T3 | a workspace admin | the workspace admin has transferred the ownership | the new owner gets notified |
| T4 | a pending ownership transfer | the receiving party has not accepted it | the ownership stays with the current owner |
| T5 | a workspace admin whose connection drops partway | the workspace admin tries to transfer the ownership | nothing is changed and the workspace admin is told it failed |

### Traceability

| Requirement | Tests | Open questions |
|---|---|---|
| R1: Workspace admins can transfer ownership to another member. | T1, T4, T5 | Does the receiving person need to accept before ownership or access changes?<br>What should happen if someone tries to transfer the ownership and it fails?<br>How would you find out who transferred the ownership, or stop someone misusing it? |
| R2: The current owner should confirm the transfer and the new owner gets notified. | T2, T3 |  |
| R3: The transfer should be simple and safe. | none | What exactly would count as simple and safe here? |

## File upload (Bad, prose)

```text
Members can upload common file types to a project. Files can be shared with other members and deleted by whoever uploaded them. Deleted files are gone permanently.
```

**19/100, does not compile.** This spec is not ready to build. It has 2 serious gaps about the file.

Read as: member → upload → file

### Issues (6)

- **critical: Shared file deletion semantics conflict**
  > Files can be shared with other members and deleted by whoever uploaded them.

  > Deleted files are gone permanently.

  - Why: Files can be shared and also deleted for good. The spec does not say what the people they were shared with are left with.
  - Fix: Say whether deleting a shared file removes it for everyone, breaks shared links, or needs a new owner first.
  - Question: When a shared file is deleted, what happens for everyone it was shared with?
- **high: File deletion permissions are underspecified**
  > Files can be shared with other members and deleted by whoever uploaded them.

  - Why: Only the uploader can delete a file, but nothing covers what happens when they leave or an admin needs it gone.
  - Fix: Say whether admins and owners can also delete it, and what happens once the uploader has left.
  - Question: Who can delete a file after the uploader leaves?
- **medium: Data constraints are missing**
  > Members can upload common file types to a project.

  - Why: People can upload the file, but the spec sets no limits on what counts as valid.
  - Fix: Say which parts of a file are required, how large it can be, and whether duplicates are allowed.
  - Question: What makes a file invalid, a duplicate or too large?
- **medium: Failure behavior is not specified**
  > Members can upload common file types to a project.

  - Why: Only the successful path is described. Nothing says what happens when it does not work.
  - Fix: Say what people see when the action fails, whether it is retried, and what state is left behind.
  - Question: What should happen if someone tries to upload the file and it fails?
- **medium: Security and abuse controls are unstated**
  > Files can be shared with other members and deleted by whoever uploaded them.

  - Why: Letting people delete the file is sensitive, but nothing says it is logged or limited.
  - Fix: Say what is written to an audit log and whether the action is rate limited.
  - Question: How would you find out who deleted the file, or stop someone misusing it?
- **medium: Supported file types are undefined**
  > Members can upload common file types to a project.

  - Why: 'common file types' can mean a different list to every reader.
  - Fix: List the allowed MIME types or extensions, the maximum size, and what people see for an unsupported file.
  - Question: Which exact file types are supported or rejected?

### Worth checking, not scored (0)

None.

### Acceptance tests

| | Given | When | Then |
|---|---|---|---|
| T1 | a member | the member tries to upload common file types to a project | the file is uploaded |
| T2 | an authorised person | the authorised person tries to share the file with other members | the file is shared |
| T3 | whoever uploaded them | whoever uploaded them tries to delete the file | the file is deleted |
| T4 | a member | the member has uploaded the file | deleted files are gone permanently |
| T5 | a file with a missing, duplicate or oversized value | the member tries to upload the file | the file is not saved and the message names the problem |
| T6 | a member whose connection drops partway | the member tries to upload the file | nothing is changed and the member is told it failed |

### Traceability

| Requirement | Tests | Open questions |
|---|---|---|
| R1: Members can upload common file types to a project. | T1, T5, T6 | Which exact file types are supported or rejected?<br>What makes a file invalid, a duplicate or too large?<br>What should happen if someone tries to upload the file and it fails? |
| R2: Files can be shared with other members and deleted by whoever uploaded them. | T2, T3 | Who can delete a file after the uploader leaves?<br>When a shared file is deleted, what happens for everyone it was shared with?<br>How would you find out who deleted the file, or stop someone misusing it? |
| R3: Deleted files are gone permanently. | T4 | When a shared file is deleted, what happens for everyone it was shared with? |

## Workspace admin (Bad, nested bullets)

```text
**Workspace admin**

1. Admins can:
   - invite members
   - remove members from the workspace
2. Members can view projects
3. The admin page should be easy to use
```

**22/100, does not compile.** This spec is not ready to build. It has 3 serious gaps about the member.

Read as: admin → invite → member

### Issues (6)

- **high: Invitation lifecycle is incomplete**
  > invite members

  - Why: The spec creates an invitation but never says how it ends: cancelled, expired or completed.
  - Fix: List the states an invitation can be in, who can change them, and which ones are final.
  - Question: How can an invitation be cancelled, expire or complete?
- **high: Member removal lifecycle is undefined**
  > remove members from the workspace

  - Why: Removing a member ends their access, but the spec does not say what happens to their work or whether they can come back.
  - Fix: Say what happens to what they created, whether they are told, and how they can rejoin.
  - Question: What happens to the removed member and to what they created?
- **high: Protected member removal rules are undefined**
  > remove members from the workspace

  - Why: The spec does not say whether owners, other admins, or the last remaining admin can be removed.
  - Fix: Say whether people can remove themselves, an owner, another admin, or the last admin.
  - Question: Who cannot be removed?
- **medium: Failure behavior is not specified**
  > invite members

  - Why: Only the successful path is described. Nothing says what happens when it does not work.
  - Fix: Say what people see when the action fails, whether it is retried, and what state is left behind.
  - Question: What should happen if someone tries to invite the member and it fails?
- **medium: Security and abuse controls are unstated**
  > remove members from the workspace

  - Why: Letting people remove the member is sensitive, but nothing says it is logged or limited.
  - Fix: Say what is written to an audit log and whether the action is rate limited.
  - Question: How would you find out who removed the member, or stop someone misusing it?
- **medium: Unverifiable language needs a measurable target**
  > The admin page should be easy to use

  - Why: 'easy' cannot be tested without a number or something a person can observe.
  - Fix: Replace the wording with a limit, a time or a result that can be checked.
  - Question: What exactly would count as easy here?

### Worth checking, not scored (0)

None.

### Acceptance tests

| | Given | When | Then |
|---|---|---|---|
| T1 | an admin | the admin tries to invite the member | the member is invited |
| T2 | an admin | the admin tries to remove the member from the workspace | the member is removed |
| T3 | a member | the member tries to view the project | the project is shown |
| T4 | an invitation that was cancelled or has expired | someone tries to use it | the invitation stays cancelled or expired, and the reason is shown |
| T5 | an admin whose connection drops partway | the admin tries to invite the member | nothing is changed and the admin is told it failed |

### Traceability

| Requirement | Tests | Open questions |
|---|---|---|
| R1: invite members | T1, T4, T5 | How can an invitation be cancelled, expire or complete?<br>What should happen if someone tries to invite the member and it fails? |
| R2: remove members from the workspace | T2 | What happens to the removed member and to what they created?<br>Who cannot be removed?<br>How would you find out who removed the member, or stop someone misusing it? |
| R3: Members can view projects | T3 |  |
| R4: The admin page should be easy to use | none | What exactly would count as easy here? |
