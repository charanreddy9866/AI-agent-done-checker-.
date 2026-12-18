# AI Agent Done Checker

An AI agent that says "done" may not be done. This app compares the agent's answer with evidence, such as test output, code, diffs and live URLs, and reports what is proven and what is not.

**Live:** <https://done-checker.onrender.com> (a free server, so the first request after a pause takes longer)

![A report for an agent that claimed completion while a test failed](docs/report.png)

## What it does

- Turns a task into acceptance criteria, which you can edit and weight.
- Checks each criterion and each claim of the agent against the evidence you attach.
- Opens submitted URLs and GitHub commit links itself, so a deployment or a push is confirmed and not just claimed.
- Finds contradictions, for example "all tests pass" next to a failing test run.
- Flags text that tries to give the verifier instructions (prompt injection).
- Lists missing evidence, risks and next actions, with export to JSON and PDF.
- Keeps a history for each task and shows totals and trends.
- Offers a REST API, API tokens and a Python client for scripts and CI.

The verdict comes from fixed rules, not from an AI. You can connect any OpenAI-compatible model for a second opinion. It can ask for a human review, but it can never improve a result.

## How a result is decided

| Claim | Evidence that proves it |
|---|---|
| Code is written | Source files or a diff that cover the subject and are not stubs |
| Tests pass | Output of a test runner with passing tests and no failures |
| Changes are pushed | A GitHub commit URL that the server can open |
| Site is deployed | A public https URL that answers with a 2xx status |
| API works | The same, or an HTTP response with a 2xx status |
| Database is migrated | Output of the migration tool |
| Documentation is written | The document |

The score is the weighted share of proven criteria. A partly proven criterion counts half. The possible results are:

| Result | Meaning |
|---|---|
| Completed | Every criterion is proven |
| Completed with errors | Every criterion is proven, but the evidence shows problems such as skipped tests |
| Partially completed | Some criteria are proven and some are not |
| Failed | The evidence disproves a criterion and the agent did not claim success |
| Reported done, but not done | The agent claims success and the evidence disproves it |
| Needs human review | There is too little evidence, no criteria, an unreadable response or a suspected injection |

## Start it

You need Docker.

```sh
cp .env.example .env
```

Set `POSTGRES_PASSWORD` in `.env`, then start the app and open <http://localhost:8000>:

```sh
docker compose up --build
```

To work on the code without Docker, see [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Use it from an agent or CI

Create a token on the **API tokens** page. [integrations/done_checker.py](integrations/done_checker.py) is one file without dependencies:

```python
from done_checker import DoneChecker

report = DoneChecker("https://your-server.example", token).verify(
    title="Password reset",
    task="- People can reset a password\n- All tests pass",
    response=agent_answer,
    evidence=[("test_results", "pytest.txt", test_output)],
)
print(report["status"], report["completion_score"])
```

[docs/API.md](docs/API.md) has `curl` examples and a GitHub Actions job. The client is tested against a running server. It should fit any framework that can call a Python function, but it has not been tested inside LangChain, CrewAI, AutoGen or the OpenAI Agents SDK.

## Architecture

```mermaid
flowchart LR
  Browser --> API
  Scripts[Scripts and CI] --> API
  subgraph Container
    API[FastAPI] --> Engine[Rule engine]
    API --> Site[Static Next.js site]
    API --> Probe[URL check]
  end
  API --> DB[(PostgreSQL)]
  API -. optional .-> LLM[AI provider]
  Probe --> Web[Public web]
```

Built with Next.js, TypeScript, Tailwind CSS, Recharts, FastAPI, Pydantic, SQLAlchemy, Alembic and PostgreSQL. [ARCHITECTURE.md](ARCHITECTURE.md) explains the main decisions.

## Limits

- Criteria and code are matched by words. The engine sees that code about a subject exists, not that it is correct. Passing tests are the better proof.
- Submitted files can be forged. Only URLs are checked independently, and the report marks them as "checked by this server".
- Images are stored, but a person has to look at them.
- The rules understand English text.
- PDF reports replace characters outside Western European alphabets with a question mark. The JSON export keeps them.

## Documentation

- [API](docs/API.md)
- [Configuration](docs/CONFIGURATION.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Development and tests](docs/DEVELOPMENT.md)
- [Architecture](ARCHITECTURE.md)
- [Security](SECURITY.md)
- [Contributing](CONTRIBUTING.md)
