# Team A: Socratic engine

## Module split

| Module | Scope | Folder | Owner | Backup |
|---|---|---|---|---|
| A1 Sandbox execution | `run_tests` | `engine/sandbox/` | @johannehasley-code | @kenzabenjellounpro |

| A2 Error classification | `classify_error` | `engine/classify/` | @kenzabenjellounpro | @johannehasley-code |

| A3 Dialogue policy | `next_hint_level`, conversation state, `Engine.respond` | `engine/policy/` | @Shin-Yuro | @a37667554-cpu |

| A4 Guardrails | `leak_score`, insistence detection, regeneration | `engine/guardrails/` | @a37667554-cpu | @Shin-Yuro |

| A5 Prompts | `render_prompt`, `prompts/` | `engine/prompts.py`, `prompts/` | @johannehasley-code | @Shin-Yuro |

Mirrored in `.github/CODEOWNERS`.

## Change log

- 2026-12-09: module owners and backups assigned (A1 delivered, A2 in review).