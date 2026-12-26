// Written by scripts/build_sample.py. Do not edit.
window.SPECLINT_SAMPLE = {
 "report": {
  "spec_version_id": null,
  "title": "Group chat",
  "domain": "general",
  "risk_overlays": [],
  "verdict": "does_not_compile",
  "score": 13,
  "score_breakdown": {
   "base_score": 100,
   "strictness": "balanced",
   "strictness_multiplier": 1.0,
   "domain": "general",
   "risk_overlays": [],
   "weights": {
    "critical": 28,
    "high": 17,
    "medium": 9,
    "low": 4
   },
   "penalties": [
    {
     "severity": "high",
     "count": 3,
     "weight": 17,
     "subtotal": 51.0
    },
    {
     "severity": "medium",
     "count": 4,
     "weight": 9,
     "subtotal": 36.0
    }
   ],
   "total_penalty": 87.0,
   "explanation": "Score is out of 100: 100 minus severity-weighted issue penalties, adjusted by strictness and domain context."
  },
  "severity_counts": {
   "critical": 0,
   "high": 3,
   "medium": 4,
   "low": 0
  },
  "category_docs": [
   {
    "type": "ambiguity",
    "label": "Ambiguity",
    "checks_for": "Missing actors, unclear references, and wording that can be implemented multiple ways."
   },
   {
    "type": "unverifiable_claim",
    "label": "Unverifiable claim",
    "checks_for": "Words like fast, easy, simple, or soon that need measurable pass/fail criteria."
   },
   {
    "type": "permission_gap",
    "label": "Permission gap",
    "checks_for": "Sensitive actions without role boundaries, denial behavior, or abuse controls."
   },
   {
    "type": "consent_gap",
    "label": "Consent gap",
    "checks_for": "Transfers of ownership, role, or access where the receiving party may need to accept or decline."
   },
   {
    "type": "lifecycle_gap",
    "label": "Lifecycle gap",
    "checks_for": "Objects with states such as invited, expired, paid, cancelled, or failed but no transitions."
   },
   {
    "type": "data_constraint_gap",
    "label": "Data constraint gap",
    "checks_for": "Persistent data without limits, uniqueness, ownership, retention, or validation rules."
   },
   {
    "type": "failure_mode_gap",
    "label": "Failure mode gap",
    "checks_for": "Happy-path-only specs that omit errors, retries, timeouts, empty states, or recovery."
   },
   {
    "type": "contradiction",
    "label": "Contradiction",
    "checks_for": "Rules that cannot both be true unless the spec defines explicit precedence."
   }
  ],
  "strictness_note": "Balanced - close to planning, default rubric, catches real holes.",
  "domain_note": "Domain: general. No risk overlays selected.",
  "summary": "This spec is not ready to build. It has 3 serious gaps.",
  "intent": {
   "actors": [
    "anyone",
    "people",
    "student"
   ],
   "entities": [
    "group chat",
    "people"
   ],
   "actions": [
    "add",
    "create",
    "remove"
   ],
   "states": [],
   "explicit_rules": []
  },
  "reading": {
   "actor": "student",
   "action": "create",
   "object": "group chat",
   "certain": true,
   "note": null
  },
  "issues": [
   {
    "id": "issue_6d24d9a22d",
    "rule": "permission",
    "type": "permission_gap",
    "severity": "high",
    "base_severity": null,
    "title": "No limit on who can remove people",
    "evidence": "Anyone in the group can add or remove people.",
    "evidence_quotes": [
     "Anyone in the group can add or remove people."
    ],
    "why_it_matters": "As written, anyone can remove people. The spec does not say who can't.",
    "to_decide": "Who can remove people, and who can't? Say what everyone else sees.",
    "to_answer": [
     "- Who is allowed: [Decide: who can remove people, and who can't?]"
    ],
    "context_note": null,
    "context_multiplier": null
   },
   {
    "id": "issue_4dd85c68a8",
    "rule": "member_removal",
    "type": "lifecycle_gap",
    "severity": "high",
    "base_severity": null,
    "title": "No one says what happens to a removed person's work",
    "evidence": "Anyone in the group can add or remove people.",
    "evidence_quotes": [
     "Anyone in the group can add or remove people."
    ],
    "why_it_matters": "Removing a person ends their access, but the spec does not say what happens to their work or whether they can come back.",
    "to_decide": "What happens to the removed person and to what they created? Say whether they are told, and how they can come back.",
    "to_answer": [
     "- After a removal: [Decide: what happens to the removed person's work, and how they can come back]"
    ],
    "context_note": null,
    "context_multiplier": null
   },
   {
    "id": "issue_c591ff9f04",
    "rule": "protected_members",
    "type": "permission_gap",
    "severity": "high",
    "base_severity": null,
    "title": "No one says who can't be removed",
    "evidence": "Anyone in the group can add or remove people.",
    "evidence_quotes": [
     "Anyone in the group can add or remove people."
    ],
    "why_it_matters": "The spec does not say whether owners, other admins, or the last remaining admin can be removed.",
    "to_decide": "Who cannot be removed? Cover owners, other admins, the last admin, and people removing themselves.",
    "to_answer": [
     "- Who cannot be removed: [Decide: whether that includes owners, other admins or the last admin]"
    ],
    "context_note": null,
    "context_multiplier": null
   },
   {
    "id": "issue_94d0461634",
    "rule": "vague",
    "type": "unverifiable_claim",
    "severity": "medium",
    "base_severity": null,
    "title": "'fast' can't be tested",
    "evidence": "Messages should load fast.",
    "evidence_quotes": [
     "Messages should load fast."
    ],
    "why_it_matters": "'fast' cannot be tested without a number or something a person can observe.",
    "to_decide": "What does 'fast' mean here? Give a limit, a time, or a result someone can check.",
    "to_answer": [
     "- \"fast\" in \"Messages should load fast\": [Decide: a limit, a time or a result someone can check]"
    ],
    "context_note": null,
    "context_multiplier": null
   },
   {
    "id": "issue_2e0c514a9a",
    "rule": "data_constraints",
    "type": "data_constraint_gap",
    "severity": "medium",
    "base_severity": null,
    "title": "No one says what makes a group chat invalid",
    "evidence": "Students can create a group chat for their project.",
    "evidence_quotes": [
     "Students can create a group chat for their project."
    ],
    "why_it_matters": "People can create the group chat, but the spec sets no limits on what counts as valid.",
    "to_decide": "What makes a group chat invalid, a duplicate or too large? Say which parts are required.",
    "to_answer": [
     "- Valid input: [Decide: what makes a group chat invalid, a duplicate or too large?]"
    ],
    "context_note": null,
    "context_multiplier": null
   },
   {
    "id": "issue_d6807efd4a",
    "rule": "failure",
    "type": "failure_mode_gap",
    "severity": "medium",
    "base_severity": null,
    "title": "No one says what happens if the group chat can't be created",
    "evidence": "Students can create a group chat for their project.",
    "evidence_quotes": [
     "Students can create a group chat for their project."
    ],
    "why_it_matters": "Only the successful path is described.",
    "to_decide": "What happens if the group chat can't be created? Say what people see, and whether it is tried again.",
    "to_answer": [
     "- If it fails: [Decide: what happens if the group chat can't be created]"
    ],
    "context_note": null,
    "context_multiplier": null
   },
   {
    "id": "issue_8eecc9032a",
    "rule": "security",
    "type": "permission_gap",
    "severity": "medium",
    "base_severity": null,
    "title": "Nothing is logged or limited when people are removed",
    "evidence": "Anyone in the group can add or remove people.",
    "evidence_quotes": [
     "Anyone in the group can add or remove people."
    ],
    "why_it_matters": "Letting someone remove people is sensitive, and it can be misused.",
    "to_decide": "How would you find out who removed people, or stop someone misusing it? Say what is written to a log, or how often this is allowed.",
    "to_answer": [
     "- Logging and limits: [Decide: what is logged, and how often this is allowed]"
    ],
    "context_note": null,
    "context_multiplier": null
   }
  ],
  "worth_checking": [],
  "edge_cases": [
   {
    "title": "Someone without permission tries it",
    "scenario": "A person who should not be allowed to tries to create the group chat.",
    "expected_behavior": "The request is refused, the reason is shown, and nothing changes."
   },
   {
    "title": "The item is already finished",
    "scenario": "The student acts on the group chat after it has expired, completed or been cancelled.",
    "expected_behavior": "It stays in its final state and the reason is shown."
   },
   {
    "title": "Duplicate or invalid data",
    "scenario": "The student submits a duplicate, malformed or oversized group chat.",
    "expected_behavior": "Nothing is saved and the message names the problem."
   },
   {
    "title": "The action fails partway",
    "scenario": "The connection drops while the student tries to create the group chat.",
    "expected_behavior": "No partial change is saved, and the person is told it failed."
   }
  ],
  "acceptance_tests": [
   {
    "id": "test_994e0ee181",
    "name": "Student can create the group chat",
    "given": "a student",
    "when": "the student creates a group chat for their project",
    "then": "the group chat is created",
    "covers_issue_ids": []
   },
   {
    "id": "test_aa8d722499",
    "name": "Anyone can add the people",
    "given": "anyone in the group",
    "when": "they add people",
    "then": "the people are added",
    "covers_issue_ids": []
   },
   {
    "id": "test_346e728745",
    "name": "Anyone can remove the people",
    "given": "anyone in the group",
    "when": "they remove people",
    "then": "the people are removed",
    "covers_issue_ids": []
   },
   {
    "id": "test_679c9129f2",
    "name": "Anyone without permission cannot add the people",
    "given": "anyone who should not have this permission",
    "when": "they try to add the people",
    "then": "the request is refused and the people is not added",
    "covers_issue_ids": [
     "issue_6d24d9a22d"
    ]
   },
   {
    "id": "test_14f1506686",
    "name": "Invalid group chat is refused",
    "given": "a group chat with a missing, duplicate or oversized value",
    "when": "the student tries to create the group chat",
    "then": "the group chat is not saved and the message names the problem",
    "covers_issue_ids": [
     "issue_2e0c514a9a"
    ]
   },
   {
    "id": "test_f62da8ba9d",
    "name": "Failure to create the group chat is reported",
    "given": "a student whose connection drops partway",
    "when": "the student tries to create the group chat",
    "then": "nothing is changed and the student is told it failed",
    "covers_issue_ids": [
     "issue_d6807efd4a"
    ]
   }
  ],
  "traceability": [
   {
    "requirement": "R1: Students can create a group chat for their project.",
    "tests": [
     "test_994e0ee181",
     "test_14f1506686",
     "test_f62da8ba9d"
    ],
    "issues": [
     "issue_2e0c514a9a",
     "issue_d6807efd4a"
    ]
   },
   {
    "requirement": "R2: Anyone in the group can add or remove people.",
    "tests": [
     "test_aa8d722499",
     "test_346e728745",
     "test_679c9129f2"
    ],
    "issues": [
     "issue_6d24d9a22d",
     "issue_4dd85c68a8",
     "issue_c591ff9f04",
     "issue_8eecc9032a"
    ]
   },
   {
    "requirement": "R3: Messages should load fast.",
    "tests": [],
    "issues": [
     "issue_94d0461634"
    ]
   }
  ],
  "rewritten_spec": "# Group chat\n\nPrimary actor: student.\nPrimary object: group chat.\n\n## Requirements\n- Students can create a group chat for their project.\n- Anyone in the group can add or remove people.\n- Messages should load fast.\n\n## Decisions\n- Who is allowed: [Decide: who can remove people, and who can't?]\n- After a removal: [Decide: what happens to the removed person's work, and how they can come back]\n- Who cannot be removed: [Decide: whether that includes owners, other admins or the last admin]\n- \"fast\" in \"Messages should load fast\": [Decide: a limit, a time or a result someone can check]\n- Valid input: [Decide: what makes a group chat invalid, a duplicate or too large?]\n- If it fails: [Decide: what happens if the group chat can't be created]\n- Logging and limits: [Decide: what is logged, and how often this is allowed]"
 },
 "examples": [
  {
   "title": "Group chat",
   "spec_text": "Students can create a group chat for their project. Anyone in the group can add or remove people. Messages should load fast."
  },
  {
   "title": "Lost and found",
   "spec_text": "Students can post lost items with a photo. The finder can message the owner. Old posts are deleted after a while."
  },
  {
   "title": "Canteen food ratings",
   "spec_text": "Students can rate canteen meals from 1 to 5 stars. Anyone can edit a review. The average rating should update quickly."
  },
  {
   "title": "Sharing class notes",
   "spec_text": "Students can upload their class notes. Anyone with the link can download them. The page should be easy to search."
  },
  {
   "title": "Group chat, made smaller",
   "spec_text": "Students on a project can post messages of up to 500 characters in its group chat. New messages appear within 2 seconds. If a message can't be sent, it stays in the box and the student sees \"Not sent, try again\"."
  }
 ]
};
