# 0013: The skill does not ask which language to use

- Status: Accepted
- Date: 2026-12-26

## Context

The maintainer worried that an English speaker could get the questions in Spanish. A question about language would prevent that, but the maintainer did not want a longer questionnaire.

## Decision

The skill does not ask. It speaks the language the person writes in; if they only typed the command, the one Claude is set to, or else English. It sets `reply_language` to that language, writes the generated files in English, and says in the preview that the person can change either. The instruction is at the start of [SKILL.md](../../skills/squadsmith/SKILL.md).

## Consequences

- There is one question less, and the person can still change both languages at the preview.
- Real sessions showed that the skill adapts: the command alone gave English; requests in English, Spanish and French were answered in that language; and the command alone with Claude set to German gave German.
- Do not add a language question to the setup.
