// Written by scripts/build_sample.py. Do not edit.
window.SPECLINT_SAMPLE = {
 "report": {
  "spec_version_id": null,
  "title": "Transfer workspace ownership",
  "domain": "general",
  "risk_overlays": [],
  "verdict": "does_not_compile",
  "score": 45,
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
     "severity": "critical",
     "count": 1,
     "weight": 28,
     "subtotal": 28.0
    },
    {
     "severity": "medium",
     "count": 3,
     "weight": 9,
     "subtotal": 27.0
    }
   ],
   "total_penalty": 55.0,
   "explanation": "Score is out of 100: 100 minus severity-weighted issue penalties, adjusted by strictness and domain context."
  },
  "severity_counts": {
   "critical": 1,
   "high": 0,
   "medium": 3,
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
  "summary": "This spec is not ready to build. It has 1 serious gap.",
  "intent": {
   "actors": [
    "owner",
    "workspace admin"
   ],
   "entities": [
    "owner",
    "ownership",
    "transfer"
   ],
   "actions": [
    "confirm",
    "transfer"
   ],
   "states": [],
   "explicit_rules": []
  },
  "reading": {
   "actor": "workspace admin",
   "action": "transfer",
   "object": "workspace ownership",
   "certain": true,
   "note": null
  },
  "issues": [
   {
    "id": "issue_15b6659c25",
    "rule": "consent",
    "type": "consent_gap",
    "severity": "critical",
    "base_severity": null,
    "title": "The new owner may not have agreed",
    "evidence": "Workspace admins can transfer ownership to another member.",
    "evidence_quotes": [
     "Workspace admins can transfer ownership to another member."
    ],
    "why_it_matters": "Someone can be handed ownership or control without the spec saying whether they must accept first.",
    "to_decide": "Does the receiving person have to accept before anything changes? Say what happens if they decline or do nothing.",
    "to_answer": [
     "- Acceptance: [Decide: whether the receiving person must accept first, and what happens if they do nothing]"
    ],
    "context_note": null,
    "context_multiplier": null
   },
   {
    "id": "issue_94d05bbb16",
    "rule": "vague",
    "type": "unverifiable_claim",
    "severity": "medium",
    "base_severity": null,
    "title": "'simple' and 'safe' can't be tested",
    "evidence": "The transfer should be simple and safe.",
    "evidence_quotes": [
     "The transfer should be simple and safe."
    ],
    "why_it_matters": "'simple' and 'safe' cannot be tested without a number or something a person can observe.",
    "to_decide": "What do 'simple' and 'safe' mean here? Give a limit, a time, or a result someone can check.",
    "to_answer": [
     "- \"simple, safe\" in \"The transfer should be simple and safe\": [Decide: a limit, a time or a result someone can check]"
    ],
    "context_note": null,
    "context_multiplier": null
   },
   {
    "id": "issue_d680418fe6",
    "rule": "failure",
    "type": "failure_mode_gap",
    "severity": "medium",
    "base_severity": null,
    "title": "No one says what happens if the transfer fails",
    "evidence": "Workspace admins can transfer ownership to another member.",
    "evidence_quotes": [
     "Workspace admins can transfer ownership to another member."
    ],
    "why_it_matters": "Only the successful path is described.",
    "to_decide": "What happens if the ownership can't be transferred? Say what people see, and whether it is tried again.",
    "to_answer": [
     "- If it fails: [Decide: what happens if the ownership can't be transferred]"
    ],
    "context_note": null,
    "context_multiplier": null
   },
   {
    "id": "issue_8eec7cf52f",
    "rule": "security",
    "type": "permission_gap",
    "severity": "medium",
    "base_severity": null,
    "title": "Nothing is logged or limited when ownership is transferred",
    "evidence": "Workspace admins can transfer ownership to another member.",
    "evidence_quotes": [
     "Workspace admins can transfer ownership to another member."
    ],
    "why_it_matters": "Letting people transfer the ownership is sensitive, and people can misuse it.",
    "to_decide": "How would you find out who transferred the ownership, or stop someone misusing it? Say what is written to a log, or how often this is allowed.",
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
    "scenario": "A person who should not be allowed to tries to transfer the workspace ownership.",
    "expected_behavior": "The request is refused, the reason is shown, and nothing changes."
   },
   {
    "title": "The other person declines or does nothing",
    "scenario": "The workspace admin starts a change to the workspace ownership, but the person it affects never agrees to it.",
    "expected_behavior": "Nothing changes until they agree."
   },
   {
    "title": "The action fails partway",
    "scenario": "The connection drops while the workspace admin tries to transfer the workspace ownership.",
    "expected_behavior": "No partial change is saved, and the person is told it failed."
   }
  ],
  "acceptance_tests": [
   {
    "id": "test_e83037ede6",
    "name": "Workspace admin can transfer the ownership",
    "given": "a workspace admin",
    "when": "the workspace admin transfers ownership to another member",
    "then": "the ownership is transferred",
    "covers_issue_ids": []
   },
   {
    "id": "test_23e7541ebf",
    "name": "Owner must confirm the transfer",
    "given": "an owner",
    "when": "the owner confirms the transfer",
    "then": "the transfer is confirmed",
    "covers_issue_ids": []
   },
   {
    "id": "test_4e54161b3a",
    "name": "The new owner gets notified",
    "given": "a workspace admin",
    "when": "the workspace admin has transferred ownership",
    "then": "the new owner gets notified",
    "covers_issue_ids": []
   },
   {
    "id": "test_a9cb6e1d63",
    "name": "Nothing changes until the new owner accepts",
    "given": "a pending ownership transfer",
    "when": "the receiving party has not accepted it",
    "then": "the ownership stays with the current owner",
    "covers_issue_ids": [
     "issue_15b6659c25"
    ]
   },
   {
    "id": "test_48f8145006",
    "name": "Failure to transfer the ownership is reported",
    "given": "a workspace admin whose connection drops partway",
    "when": "the workspace admin tries to transfer the ownership",
    "then": "nothing is changed and the workspace admin is told it failed",
    "covers_issue_ids": [
     "issue_d680418fe6"
    ]
   }
  ],
  "traceability": [
   {
    "requirement": "R1: Workspace admins can transfer ownership to another member.",
    "tests": [
     "test_e83037ede6",
     "test_a9cb6e1d63",
     "test_48f8145006"
    ],
    "issues": [
     "issue_15b6659c25",
     "issue_d680418fe6",
     "issue_8eec7cf52f"
    ]
   },
   {
    "requirement": "R2: The current owner should confirm the transfer and the new owner gets notified.",
    "tests": [
     "test_23e7541ebf",
     "test_4e54161b3a"
    ],
    "issues": []
   },
   {
    "requirement": "R3: The transfer should be simple and safe.",
    "tests": [],
    "issues": [
     "issue_94d05bbb16"
    ]
   }
  ],
  "rewritten_spec": "# Transfer workspace ownership\n\nPrimary actor: workspace admin.\nPrimary object: workspace ownership.\n\n## Requirements\n- Workspace admins can transfer ownership to another member.\n- The current owner should confirm the transfer and the new owner gets notified.\n- The transfer should be simple and safe.\n\n## Decisions\n- Acceptance: [Decide: whether the receiving person must accept first, and what happens if they do nothing]\n- \"simple, safe\" in \"The transfer should be simple and safe\": [Decide: a limit, a time or a result someone can check]\n- If it fails: [Decide: what happens if the ownership can't be transferred]\n- Logging and limits: [Decide: what is logged, and how often this is allowed]"
 },
 "examples": [
  {
   "title": "Transfer workspace ownership",
   "spec_text": "Workspace admins can transfer ownership to another member. The current owner should confirm the transfer and the new owner gets notified. The transfer should be simple and safe."
  },
  {
   "title": "Two-factor authentication setup",
   "spec_text": "Users can enable two-factor authentication from account settings. They scan a QR code and enter a verification code. The setup should be secure and easy to recover from."
  },
  {
   "title": "Password reset flow",
   "spec_text": "Users can reset their password by entering their email address. If the account exists, send a reset link. The link should expire and the process should prevent abuse."
  },
  {
   "title": "Connect GitHub repository",
   "spec_text": "Workspace admins can connect a GitHub repository to a project. The app imports pull requests and issues after authorization. The connection should be fast, reliable, and easy to disconnect."
  }
 ]
};
