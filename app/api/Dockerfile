# Stage 1: Build the virtual environment with dependencies

FROM python:3.13-slim AS build

WORKDIR /app

COPY requirements.txt .

RUN python -m venv /venv && \
    /venv/bin/pip install --upgrade pip && \
    /venv/bin/pip install -r requirements.txt

# Stage 2: Create the final image with the virtual environment and application code

FROM python:3.13-slim

WORKDIR /app

ENV PATH="/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

COPY --from=build /venv /venv
COPY alembic.ini ./
COPY alembic ./alembic
COPY hisaab ./hisaab

ARG APP_VERSION=dev 
ARG GIT_SHA=unknown

ENV APP_VERSION=$APP_VERSION \
    GIT_SHA=$GIT_SHA


USER 10001:10001

EXPOSE 8000
CMD ["uvicorn", "hisaab.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]