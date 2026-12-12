from app.core.config import BASE_DIR, Settings


def test_env_example_is_valid_and_parses_inline_comments():
    settings = Settings(_env_file=BASE_DIR / ".env.example")
    assert settings.environment == "development"
    assert settings.port == 8000
    assert settings.fish_model == "s2.1-pro-free"
    assert settings.fish_api_key is None  # vacío = no configurada
    assert settings.kokoro_enabled is False
    assert settings.local_device == "cpu"


def test_secret_is_never_exposed_in_repr():
    settings = Settings(_env_file=None, fish_api_key="super-secreta")
    assert "super-secreta" not in repr(settings)
    assert settings.fish_api_key.get_secret_value() == "super-secreta"
