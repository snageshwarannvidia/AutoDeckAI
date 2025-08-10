## Logging & Monitoring

- Structured JSON logs via `python-json-logger` in `app/logging_config.py`.
- Default level from `LOG_LEVEL` (INFO fallback).
- Outputs to STDOUT; optional file logs when `LOG_TO_FILE=true`:
  - App logs: `/var/log/autodeck/app.log` (falls back to `./logs/app.log` if not writable)
  - AI calls: `/var/log/autodeck/ai_calls.log` when `LOG_AI_CALLS=true`
- Privacy:
  - Never logs raw prompts or document text.
  - Uses `prompt_preview` (first 100 chars + SHA-256 suffix), and masks emails unless `LOG_ALLOW_EMAILS=true`.

Env vars:

```
LOG_LEVEL=INFO|DEBUG
LOG_TO_FILE=true|false
LOG_AI_CALLS=true|false
ENV=prod|uat|dev
SERVICE_NAME=autodeck-api
LOG_ALLOW_EMAILS=true|false
```

FastAPI (optional, if you migrate):
- Use `app/middleware/logging.py` `LoggingMiddleware` as the first middleware.
- If using Gunicorn/Uvicorn, use JSON access logs and avoid duplicate app logs.

NGINX JSON access log (if present):

```
log_format json_combined escape=json
  '{ "ts":"$time_iso8601","ip":"$remote_addr","method":"$request_method",'
  '"path":"$uri","status":$status,"bytes":$body_bytes_sent,'
  '"referer":"$http_referer","ua":"$http_user_agent","rt_ms":$request_time }';
access_log /var/log/nginx/autodeck.access.json json_combined;
```

Reload NGINX.

Log rotation (Linux):

```
/var/log/autodeck/*.log {
  daily
  rotate 14
  compress
  missingok
  notifempty
  create 0640 appuser appgroup
}
```

Ensure `/var/log/autodeck/` exists.

Shipping (Grafana Loki / OpenSearch):
- Loki: run Promtail to tail `/var/log/autodeck/*.log` and container STDOUT; label by `service`, `env`, `hostname`.
- OpenSearch: use Filebeat with JSON parsing; index by `service` and `env`.

Acceptance tests:
- Start the app (`python run.py`) and generate a presentation:
  - Expect a single JSON line with `request_summary` including `request_id` and `latency_ms`.
- Trigger an error (e.g., break the LLM endpoint) to see `generation_error` with stacktrace.
- Set `LOG_AI_CALLS=true` and verify `logs/ai_calls.log` (or `/var/log/autodeck/ai_calls.log`) contains JSON lines for AI calls.

