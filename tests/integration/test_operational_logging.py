import json
from pathlib import Path

import pytest

from application.composition import build_application
from core.ports.logging import LogChannel
from core.services.ingestion import IngestionFailedError


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


class FailingOperationalLogger:
    def log(self, *args, **kwargs) -> None:
        raise OSError("logging unavailable")


def test_runtime_error_job_and_audit_logs_are_separate_and_secret_safe(
    tmp_path: Path,
) -> None:
    article = tmp_path / "logging.md"
    article.write_text("# Logging\n\nOperational events are explicit.\n", encoding="utf-8")
    app = build_application(tmp_path)

    result = app.ingest(str(article), kind="file", promote=False)
    broken_pdf = tmp_path / "broken.pdf"
    broken_pdf.write_bytes(b"not a valid PDF")
    with pytest.raises(IngestionFailedError):
        app.ingest(str(broken_pdf), kind="file", promote=False)
    with pytest.raises(ValueError):
        app.ingest("sk-supersecret123456", kind="unsupported")
    app.operational_logger.log(
        LogChannel.RUNTIME,
        "nested-secret-fixture",
        {
            "nested": {
                "access_token": "opaque-access-value",
                "client_secret": "opaque-client-value",
                "cookie": "structured-cookie-value",
                "sessionid": "structured-session-value",
                "session_cookie": "structured-session-cookie-value",
                "private_key": "structured-private-key-value",
                "clientSecret": "camel-client-secret-value",
                "accessToken": "camel-access-token-value",
                "refreshToken": "camel-refresh-token-value",
                "databasePassword": "camel-database-password-value",
                "headers": {"x-trace": "safe", "Cookie": "nested-cookie-value"},
            }
        },
        correlation_id="redaction-check",
    )
    app.operational_logger.log(
        LogChannel.RUNTIME,
        "reserved-and-embedded-secret-fixture",
        {
            "timestamp": "spoofed",
            "channel": "spoofed",
            "event": "spoofed",
            "correlation_id": "spoofed",
            "url": "https://api.example/items?access_token=url-secret&limit=5",
            "dsn": "postgresql://reader:dsn-password@localhost/brain",
            "header": "Cookie: sessionid=cookie-secret; theme=dark",
            "document": "-----BEGIN PRIVATE KEY-----\npem-secret\n-----END PRIVATE KEY-----",
        },
        correlation_id="reserved-check",
    )

    logs = tmp_path / "data" / "logs"
    runtime = read_jsonl(logs / "runtime.jsonl")
    errors = read_jsonl(logs / "error.jsonl")
    jobs = read_jsonl(logs / "job.jsonl")
    audit_paths = list((tmp_path / "brain" / "99_system" / "audit").glob("*.jsonl"))

    assert {event["state"] for event in runtime if "state" in event} >= {
        "started",
        "completed",
        "failed",
    }
    assert errors[-1]["event"] == "ingest"
    assert errors[-1]["error_type"] == "ValueError"
    completed = next(event for event in jobs if event["state"] == "completed")
    failed = next(event for event in jobs if event["state"] == "failed")
    assert completed["job_id"] == result["job_id"]
    assert completed["source_id"] == result["source_id"]
    assert failed["retryable"] is True
    assert audit_paths
    combined = "\n".join(path.read_text(encoding="utf-8") for path in logs.glob("*.jsonl"))
    assert "sk-supersecret123456" not in combined
    assert "opaque-access-value" not in combined
    assert "opaque-client-value" not in combined
    assert "structured-cookie-value" not in combined
    assert "structured-session-value" not in combined
    assert "structured-session-cookie-value" not in combined
    assert "structured-private-key-value" not in combined
    assert "camel-client-secret-value" not in combined
    assert "camel-access-token-value" not in combined
    assert "camel-refresh-token-value" not in combined
    assert "camel-database-password-value" not in combined
    assert "nested-cookie-value" not in combined
    assert "url-secret" not in combined
    assert "dsn-password" not in combined
    assert "cookie-secret" not in combined
    assert "pem-secret" not in combined
    assert "[REDACTED]" in combined
    reserved = next(event for event in runtime if event["event"] == "reserved-and-embedded-secret-fixture")
    assert reserved["channel"] == "runtime"
    assert reserved["correlation_id"] == "reserved-check"
    assert reserved["timestamp"] != "spoofed"


def test_operational_logging_failure_never_changes_business_outcome(
    tmp_path: Path,
) -> None:
    article = tmp_path / "durable.md"
    article.write_text("# Durable\n\nCanonical work must win.\n", encoding="utf-8")
    app = build_application(tmp_path)
    app.operational_logger = FailingOperationalLogger()

    result = app.ingest(str(article), kind="file", promote=True)

    assert app.repositories["source"].get(result["source_id"])
    assert app.repositories["knowledge"].get(result["curation"][0]["knowledge_id"])
    with pytest.raises(ValueError, match="unsupported ingestion kind"):
        app.ingest("anything", kind="unsupported")


def test_logger_initialization_failure_degrades_health_without_blocking_work(
    tmp_path: Path,
) -> None:
    logs = tmp_path / "data" / "logs"
    logs.parent.mkdir(parents=True)
    logs.write_text("directory path is occupied", encoding="utf-8")

    app = build_application(tmp_path)
    project = app.create_project(
        name="Logging fallback",
        goal="Keep canonical work available",
        current_state="active",
        constraints=[],
        locked_items=[],
        next_recommended_action="Repair operational logs",
        actor="user",
    )

    assert app.repositories["project"].get(project.id).id == project.id
    assert any(
        issue["kind"] == "operational_logging_unavailable"
        for issue in app.health()["issues"]
    )
