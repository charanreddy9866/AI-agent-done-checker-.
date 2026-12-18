# Architecture

One container serves the API and the website. PostgreSQL stores everything else.

| Folder | Content |
|---|---|
| `backend/app/engine` | The rules. No web, database or network code. |
| `backend/app/ai` | Optional AI review behind the `LLMProvider` interface |
| `backend/app/api` | REST endpoints |
| `backend/app/service.py` | Connects the engine, the URL check, the AI review and the database |
| `backend/migrations` | Alembic migrations |
| `frontend/app`, `frontend/components` | Pages and components |
| `integrations` | Python client |

## A verification, step by step

1. `service.py` loads the task and its evidence, and opens submitted URLs.
2. `engine/evidence.py` decides for each piece what it proves, disproves or leaves open.
3. `engine/criteria.py` decides which kinds of evidence a criterion needs.
4. `engine/verify.py` compares both, checks the agent's claims and calculates the score and the result.
5. If an AI provider is set up, `ai/reviewer.py` adds its opinion.
6. The report is stored and not changed afterwards.

## Decisions

**Rules decide, AI advises.** The same input always gives the same verdict, and text that manipulates a model cannot produce a pass. `apply_review` can only make a result more careful. If the provider fails, the report says so and the rules still give a result.

**Evidence has strength.** Strong evidence proves a claim. Weak evidence, such as a stub or pasted push output, only supports it. Any contradiction wins over support.

**One address for site and API.** The session cookie can be `SameSite=Strict`, no cross-origin access is needed and there is one service to host. The site is a static Next.js export, so task pages use `?id=` addresses.

**Evidence is stored in the database.** Free hosting often deletes local files on restart. Files are limited to 1 MB, so the database can hold them.

**Rate limits are in memory.** This is enough for one server process. To run several, move the limiter to a shared store such as Redis.

## Add an AI provider

Implement `LLMProvider` from `backend/app/ai/provider.py` and return it from `build_provider`. Services with an OpenAI-compatible endpoint need only settings.
