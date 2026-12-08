FROM python:3.12-slim AS build
WORKDIR /build
COPY pyproject.toml ./
COPY token_tide/ ./token_tide/
RUN python -m venv /opt/venv \
    && /opt/venv/bin/python -m pip install --no-cache-dir .

FROM python:3.12-slim
ARG TOKEN_TIDE_COMMIT=unknown
ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    TOKEN_TIDE_COMMIT="${TOKEN_TIDE_COMMIT}"
WORKDIR /app
RUN groupadd --gid 10001 token-tide \
    && useradd --uid 10001 --gid 10001 --no-create-home token-tide \
    && chown 10001:10001 /app
COPY --from=build /opt/venv /opt/venv
COPY alembic.ini ./
COPY migrations/ ./migrations/
USER 10001:10001
EXPOSE 8080
CMD ["/bin/sh", "-c", "umask 027 && alembic upgrade head && exec token-tide"]
