# Configuration

All settings are environment variables. The server refuses to start with an invalid combination.

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./dev.db` | Use `postgresql://user:password@host/name` outside development |
| `ENVIRONMENT` | `development` | The Docker image sets `production` |
| `STATIC_DIR` | none | Folder of the built site. The Docker image sets it. |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `ALLOW_REGISTRATION` | `true` | Whether anyone can create an account |
| `BOOTSTRAP_ADMIN_EMAIL`, `BOOTSTRAP_ADMIN_PASSWORD` | none | Creates the first administrator once |
| `SESSION_HOURS` | `12` | How long a sign-in lasts |
| `COOKIE_SECURE` | `true` | Turn off only for local http |
| `CORS_ORIGINS` | none | Other sites that may call the API with a token, separated by commas |
| `TRUSTED_PROXY_HOPS` | `0` | Number of proxies in front of the server that add to `X-Forwarded-For` |
| `MAX_UPLOAD_BYTES` | `1000000` | Largest piece of evidence |
| `MAX_TASKS_PER_USER` | `200` | |
| `MAX_EVIDENCE_PER_TASK` | `20` | |
| `MAX_VERIFICATIONS_PER_TASK` | `50` | Older reports are deleted |
| `LOGIN_ATTEMPTS_PER_15_MINUTES` | `10` | Per account. An address gets three times as many. |
| `WRITES_PER_MINUTE` | `60` | Changes per user |
| `URL_CHECKS_ENABLED` | `true` | Whether the server opens submitted URLs |
| `URL_CHECK_TIMEOUT_SECONDS` | `8` | |
| `LLM_PROVIDER` | `none` | `openai_compatible` turns on the AI review |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | Address before `/chat/completions` |
| `LLM_MODEL` | none | Required with a provider. The model must support JSON output. |
| `LLM_API_KEY` | none | |
| `LLM_TIMEOUT_SECONDS` | `45` | |
