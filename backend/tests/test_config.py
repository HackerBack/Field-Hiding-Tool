from app.core.config import Settings


def test_settings_parses_cors_allowed_origins_from_environment(monkeypatch):
    monkeypatch.setenv(
        "CORS_ALLOW_ORIGINS",
        "https://review.example.com, http://127.0.0.1:5174 ,",
    )

    settings = Settings()

    assert settings.cors_allow_origins == [
        "https://review.example.com",
        "http://127.0.0.1:5174",
    ]


def test_settings_uses_local_dev_cors_origins_by_default(monkeypatch):
    monkeypatch.delenv("CORS_ALLOW_ORIGINS", raising=False)

    settings = Settings()

    assert "http://localhost:5173" in settings.cors_allow_origins
    assert "http://127.0.0.1:5174" in settings.cors_allow_origins
