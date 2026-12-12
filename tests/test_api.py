from tests.conftest import make_wav


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert "fake" in body["providers_available"]
    assert "offline" not in body["providers_available"]


def test_security_headers(client):
    response = client.get("/api/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Request-ID"]


def test_list_providers_reports_availability(client):
    providers = {p["id"]: p for p in client.get("/api/providers").json()}
    assert providers["fake"]["available"] is True
    assert providers["offline"]["available"] is False
    assert providers["offline"]["reason"] == "Falta API key"


def test_list_voices_filters_by_language(client):
    voices = client.get("/api/providers/fake/voices", params={"language": "es"}).json()
    assert [v["id"] for v in voices] == ["fake-es"]


def test_unavailable_provider_returns_503(client):
    response = client.get("/api/providers/offline/voices")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "provider_unavailable"


def test_unknown_provider_returns_404(client):
    response = client.post("/api/tts", json={"text": "hola", "provider": "nope"})
    assert response.status_code == 404


def test_synthesize_creates_audio_and_subtitles(client, providers):
    response = client.post(
        "/api/tts",
        json={"text": "  Hola   Puno  ", "provider": "fake", "voice_id": "fake-es", "speed": 1.2, "subtitles": True},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    gen = body["generation"]
    assert body["cached"] is False
    assert gen["text"] == "Hola Puno"  # texto normalizado
    assert providers["fake"].jobs[0].options.speed == 1.2

    audio = client.get(gen["audio_url"])
    assert audio.status_code == 200
    assert audio.headers["content-type"] == "audio/mpeg"
    assert audio.content.startswith(b"ID3")

    srt = client.get(gen["subtitles_url"])
    assert srt.status_code == 200 and "hola" in srt.text


def test_second_identical_request_hits_cache(client, providers):
    payload = {"text": "Texto repetido", "provider": "fake"}
    first = client.post("/api/tts", json=payload).json()
    second = client.post("/api/tts", json=payload).json()
    assert second["cached"] is True
    assert second["generation"]["id"] == first["generation"]["id"]
    assert len(providers["fake"].jobs) == 1  # no se volvió a llamar al proveedor


def test_unsupported_format_falls_back_with_note(client):
    body = client.post("/api/tts", json={"text": "hola", "provider": "fake", "format": "opus"}).json()
    assert body["generation"]["format"] == "mp3"
    assert body["notes"]


def test_text_over_provider_limit_is_rejected(client):
    response = client.post("/api/tts", json={"text": "a" * 201, "provider": "fake"})
    assert response.status_code == 422
    assert "200" in response.json()["error"]["message"]


def test_invalid_speed_is_rejected(client):
    response = client.post("/api/tts", json={"text": "hola", "provider": "fake", "speed": 5})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_history_and_delete(client):
    gen = client.post("/api/tts", json={"text": "para borrar", "provider": "fake"}).json()["generation"]
    history = client.get("/api/generations").json()
    assert history["total"] == 1 and history["items"][0]["id"] == gen["id"]

    assert client.delete(f"/api/generations/{gen['id']}").status_code == 204
    assert client.get("/api/generations").json()["total"] == 0
    assert client.get(gen["audio_url"]).status_code == 404


def _upload_voice(client, consent=True, audio=None):
    return client.post(
        "/api/voices",
        data={"name": "Mi voz", "transcript": "Hola, esta es mi voz.", "consent": str(consent).lower()},
        files={"audio": ("muestra.wav", audio or make_wav(2.0), "audio/wav")},
    )


def test_clone_requires_consent(client):
    response = _upload_voice(client, consent=False)
    assert response.status_code == 422
    assert "permiso" in response.json()["error"]["message"]


def test_clone_rejects_non_audio(client):
    response = _upload_voice(client, audio=b"<?php echo 'hack'; ?>" * 1000)
    assert response.status_code == 415


def test_clone_and_synthesize_with_cloned_voice(client, providers):
    voice = _upload_voice(client).json()
    assert client.get("/api/voices").json()[0]["id"] == voice["id"]
    assert client.get(voice["audio_url"]).content[:4] == b"RIFF"

    # Un proveedor sin clonación debe rechazarla con un mensaje claro
    rejected = client.post("/api/tts", json={"text": "hola", "provider": "fake", "cloned_voice_id": voice["id"]})
    assert rejected.status_code == 422

    ok = client.post("/api/tts", json={"text": "hola", "provider": "fakeclone", "cloned_voice_id": voice["id"]})
    assert ok.status_code == 200, ok.text
    job = providers["fakeclone"].jobs[0]
    assert job.references[0].text == "Hola, esta es mi voz."
    assert job.references[0].audio[:4] == b"RIFF"
    assert job.references[0].path is not None

    assert client.delete(f"/api/voices/{voice['id']}").status_code == 204
    assert client.get("/api/voices").json() == []


def test_path_traversal_is_impossible(client):
    assert client.get("/api/generations/..%2F..%2Fetc%2Fpasswd/audio").status_code == 404


def test_frontend_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "VozForge" in response.text


def test_preview_generations_are_hidden_from_history(client):
    preview = client.post("/api/tts", json={"text": "Muestra", "provider": "fake", "preview": True})
    assert preview.status_code == 200
    assert client.get(preview.json()["generation"]["audio_url"]).status_code == 200
    client.post("/api/tts", json={"text": "Muestra", "provider": "fake"})

    history = client.get("/api/generations").json()
    assert history["total"] == 1
    assert history["items"][0]["id"] != preview.json()["generation"]["id"]
