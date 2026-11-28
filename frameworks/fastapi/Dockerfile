# Resolves requirements.txt for the pull request check, which exports the
# `lockfile` stage (see CONTRIBUTING.md), with the command at the top of
# requirements.in. The image below does not use it.
FROM python:3.15.1-slim-trixie@sha256:533b0b2f9b5d46fd097091cf826f27902f1d6c3bca714b6dc74551356aa97a51 AS resolve
RUN pip install --no-cache-dir --root-user-action=ignore uv==0.13.9
WORKDIR /app
COPY requirements.in ./
RUN uv pip compile requirements.in --python-version 3.14 \
      --python-platform x86_64-manylinux_2_28 --generate-hashes -o requirements.txt

FROM scratch AS lockfile
COPY --from=resolve /app/requirements.txt /

# As in the FastAPI "FastAPI in Containers - Docker" guide: the official Python
# image, the requirements installed first, then the code.
FROM python:3.15.1-slim-trixie@sha256:533b0b2f9b5d46fd097091cf826f27902f1d6c3bca714b6dc74551356aa97a51
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir --root-user-action=ignore --require-hashes --only-binary=:all: -r requirements.txt
COPY main.py ./
COPY templates ./templates
# Record the resolved versions of the main packages for the results.
RUN mkdir /bench && python -c "import importlib.metadata as m, platform; \
print('python', platform.python_version()); \
[print(n, m.version(n)) for n in ('fastapi', 'starlette', 'pydantic', 'uvicorn', 'uvloop', 'httptools', 'sqlmodel', 'sqlalchemy', 'psycopg', 'psycopg-binary', 'jinja2', 'python-multipart', 'asgi-csrf', 'itsdangerous', 'pwdlib', 'argon2-cffi')]" \
    > /bench/versions.txt && cat /bench/versions.txt
# Fixed dummy keys, the same in every Uvicorn worker process: Starlette's
# session cookie and asgi-csrf's token are signed with them. They protect only
# the benchmark's test accounts.
ENV SESSION_SECRET_KEY="benchmark-dummy-session-key-it-protects-nothing-0123456789abcdef" \
    ASGI_CSRF_SECRET="benchmark-dummy-csrf-key-it-protects-nothing-0123456789abcdef"
USER nobody
EXPOSE 8080
# Uvicorn with BENCH_WORKERS worker processes, as in the FastAPI "Server
# Workers" guide; uvloop and httptools are picked automatically. The access log
# is off (`fastapi run` has no option for it, so Uvicorn is started directly).
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port \"${PORT:-8080}\" --workers \"${BENCH_WORKERS:-2}\" --no-access-log"]
