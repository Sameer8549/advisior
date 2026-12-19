"""Locust load-test scenario for Advisior (50 concurrent users, realistic endpoint mix).

Mix: 40% recommend, 25% insights, 20% ask, 15% voice/transcribe (empty/invalid guard test
or mock-provider mode to avoid burning paid quotas).

Run (once locust is installed):
    locust -f load/locustfile.py --host http://127.0.0.1:8000 --users 50 --spawn-rate 10 --run-time 60s --headless
"""

from __future__ import annotations

import io
import wave

from locust import HttpUser, between, task


def _tiny_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 1600)
    return buf.getvalue()


_WAV = _tiny_wav_bytes()


class FarmerUser(HttpUser):
    wait_time = between(0.2, 0.8)

    @task(8)
    def recommend(self) -> None:
        self.client.post(
            "/v1/recommend",
            json={
                "soil": "black",
                "season": "kharif",
                "rain": "medium",
                "water": "rainfed",
                "locale": "en",
            },
            name="/v1/recommend",
        )

    @task(5)
    def insights(self) -> None:
        self.client.get(
            "/v1/insights",
            params={
                "crop_id": "jowar",
                "lat": 12.97,
                "lon": 77.59,
                "state": "Karnataka",
                "district": "Bengaluru",
                "season": "kharif",
                "soil": "black",
            },
            name="/v1/insights",
        )

    @task(4)
    def ask(self) -> None:
        self.client.post(
            "/v1/ask",
            json={
                "question": "What is PM-KISAN?",
                "lang": "en",
                "ui_lang": "en",
            },
            name="/v1/ask",
        )

    @task(3)
    def voice(self) -> None:
        self.client.post(
            "/v1/voice/transcribe",
            files={"audio": ("clip.wav", _WAV, "audio/wav")},
            data={"lang": "en"},
            name="/v1/voice/transcribe",
        )
