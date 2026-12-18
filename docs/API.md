# API

Every server has interactive documentation at `/api/docs` and the OpenAPI file at `/api/openapi.json`.

All paths start with `/api/v1`. Send `Authorization: Bearer <token>` with a token from the **API tokens** page.

| Method and path | Purpose |
|---|---|
| `POST /criteria/suggest` | Find acceptance criteria in a task |
| `GET /tasks`, `POST /tasks` | List or create tasks |
| `GET`, `PATCH`, `DELETE /tasks/{id}` | Read, change or delete a task |
| `PUT /tasks/{id}/result` | Set the agent's answer |
| `POST /tasks/{id}/evidence` | Add evidence as text |
| `POST /tasks/{id}/evidence/upload` | Upload a file (`kind` and `file` as form data) |
| `POST /tasks/{id}/evidence/url` | Add a public https URL |
| `GET /tasks/{id}/evidence/{id}/content` | Download evidence |
| `DELETE /tasks/{id}/evidence/{id}` | Delete evidence |
| `POST /tasks/{id}/verify` | Run a verification and get the report |
| `GET /tasks/{id}/verifications` | List earlier verifications |
| `GET /verifications/{id}` | Read a report |
| `GET /verifications/{id}/export?format=json` | Export a report as `json` or `pdf` |
| `GET /dashboard` | Totals and trend |

Evidence kinds: `test_results`, `log`, `source_file`, `diff`, `document`, `http_check`, `commit`, `image` and `url`. Images need the upload endpoint and URLs need the URL endpoint.

Errors have a `detail` field. 401 means that the token is missing or wrong, 404 that the item does not exist or is not yours, 409 that a limit is reached, 422 that the input is not valid and 429 that there were too many requests.

## Example

```sh
API=http://localhost:8000/api/v1
AUTH="Authorization: Bearer $DONE_CHECKER_TOKEN"

TASK=$(curl -s "$API/tasks" -H "$AUTH" --json '{"title": "Reset", "description": "Add a password reset",
  "criteria": [{"text": "All tests pass", "weight": 2}]}' | jq -r .id)
curl -s -X PUT "$API/tasks/$TASK/result" -H "$AUTH" --json '{"agent_response": "Done. All tests pass."}'
curl -s "$API/tasks/$TASK/evidence/upload" -H "$AUTH" -F kind=test_results -F file=@pytest.txt
curl -s -X POST "$API/tasks/$TASK/verify" -H "$AUTH" | jq '.status, .score'
```

## GitHub Actions

This job fails unless the evidence proves the task. Copy `integrations/done_checker.py` into your repository first.

```yaml
- run: pytest | tee pytest.txt
  continue-on-error: true
- run: >
    python done_checker.py --title "$GITHUB_REF_NAME" --task task.md --response answer.md
    --evidence test_results=pytest.txt
    --url "https://github.com/$GITHUB_REPOSITORY/commit/$GITHUB_SHA"
  env:
    DONE_CHECKER_URL: ${{ vars.DONE_CHECKER_URL }}
    DONE_CHECKER_TOKEN: ${{ secrets.DONE_CHECKER_TOKEN }}
```

The commit URL works only for public repositories, because the server opens it without signing in.
