# Running the pipeline with Docker

## How it fits together

```
Dockerfile ──docker build──▶ image (scd2-etl:latest) ──docker run──▶ container (runs main.py, then exits)
```

- **Dockerfile**: the recipe. Base OS + Python, install dependencies, copy code, set the start command.
- **Image**: the built result. A read-only snapshot of Python + packages + your code. No secrets inside.
- **Container**: one run of the image. Starts, runs `python main.py`, exits with the pipeline's exit code.

What is inside the image (`/app`):

```
/app
├─ main.py
├─ requirements.txt
├─ config/  staging_db/  staging_etl/  staging_sql_ddl/  dw_sql_scripts/
└─ logs/          <- empty; mount a host folder here to keep logs
```

What is NOT inside (see `.dockerignore`): `.env`, `.venv/`, `__pycache__/`, logs, `.git/`.
Credentials are passed when the container starts, not when the image is built.

## Build

```bash
docker build -t scd2-etl:latest .
```

Rebuild after any code or requirements change.

## Run

Postgres runs in the `postgres-db` container on the `network-alpha` network, so the ETL
container joins that network and connects by container name (inside a container,
`localhost` means the container itself, not your machine).

```bash
docker run --rm \
  --network network-alpha \
  --env-file .env \
  -e PG_HOST=postgres-db -e PG_PORT=5432 \
  -v "$PWD/logs:/app/logs" \
  scd2-etl:latest
```

| Flag | Why |
|------|-----|
| `--rm` | delete the container after it exits (the image stays) |
| `--network network-alpha` | same network as Postgres |
| `--env-file .env` | load credentials at runtime |
| `-e PG_HOST=postgres-db` | override `.env`'s `localhost` with the Postgres container name |
| `-v "$PWD/logs:/app/logs"` | keep `etl_staging.log` on your machine |

Check the result: `echo $?` prints `0` on success, `1` on failure.

If Postgres runs directly on the host (not in Docker), drop `--network` and use
`-e PG_HOST=host.docker.internal` (add `--add-host=host.docker.internal:host-gateway` on Linux).

## Useful commands

```bash
docker images scd2-etl                                     # list built images
docker run --rm -it --entrypoint sh scd2-etl:latest         # open a shell inside the image
docker image prune -f                                       # remove old untagged builds
```

## Template for similar Python batch jobs

```dockerfile
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd --create-home app && chown -R app:app /app
USER app

CMD ["python", "main.py"]
```

Checklist:

1. Pin versions in `requirements.txt` (`pip freeze` from a working venv) so every build installs the same packages.
2. Copy `requirements.txt` and install **before** copying the code, so code changes don't reinstall packages.
3. Add a `.dockerignore`; use `**/` patterns (`**/__pycache__/`) so nested folders are excluded too.
4. Never bake secrets in: no `.env` in the image, no hardcoded passwords as fallbacks in code.
5. Log to stdout (`docker logs` / terminal) and, if you want a file, write it to a mounted folder.
6. Return a non-zero exit code on failure so schedulers (cron, Airflow, Task Scheduler) can detect it.
7. Inside a container, `localhost` is the container. Use the other container's name on a shared network.
