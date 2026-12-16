"""
Araç Ustası AI — Faz 2 FastAPI Backend Entegrasyon Test Paketi

Çalıştırma:
    .venv/bin/pytest tests/test_api.py -v
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import AsyncIterator, Dict, List

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import CLEAN_DATA_DIR, Settings
from backend.app.main import create_app
from backend.app.services.llm_service import BaseLLMProvider, LLMUnavailableError
from backend.app.services.rag_service import RAGService


class FakeLLMProvider(BaseLLMProvider):
    """Testler için deterministik, çevrimdışı mock LLM sağlayıcısı."""

    def __init__(self, fail: bool = False):
        self.provider_name = "mock"
        self.model_name = "arac-ustasi-v3-mock"
        self.fail = fail
        self.last_messages: List[Dict[str, str]] = []

    async def health_check(self) -> bool:
        return not self.fail

    async def generate(self, messages: List[Dict[str, str]]) -> str:
        self.last_messages = messages
        if self.fail:
            raise LLMUnavailableError("Mock LLM çevrimdışı")
        user_msg = messages[-1]["content"]
        if "Yola Devam: Hayır" in user_msg:
            return "**Acil Durum:** Kırmızı — **Yola Devam:** Hayır, aracı derhal durdurup çekici çağırın."
        if "KRİTİK UYUMSUZLUK UYARISI" in user_msg:
            return "**Uyumluluk:** Hayır, bu OBD kodu aracın yakıt tipiyle uyumsuzdur."
        return "**Teşhis Özeti:** Doğrulanmış RAG bağlamına göre ilk kontrol adımları listelendi."

    async def stream(self, messages: List[Dict[str, str]]) -> AsyncIterator[str]:
        text = await self.generate(messages)
        for token in text.split(" "):
            yield token + " "


@pytest.fixture(scope="module")
def shared_rag() -> RAGService:
    rag = RAGService(clean_dir=str(CLEAN_DATA_DIR), ollama_url="http://localhost:11434")
    rag.engine.vektor.hazir = False  # Çevrimdışı deterministik test
    return rag


@pytest.fixture()
def client(shared_rag: RAGService):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = str(Path(tmpdir) / "test.db")
        settings = Settings(
            app_env="test",
            clean_data_dir=str(CLEAN_DATA_DIR),
            database_path=db_file,
            rate_limit_per_minute=100,
        )
        fake_llm = FakeLLMProvider()
        app = create_app(settings=settings, llm_provider=fake_llm, rag_service=shared_rag)
        with TestClient(app) as c:
            c.fake_llm = fake_llm  # type: ignore[attr-defined]
            yield c


def test_root_and_health_endpoint(client: TestClient):
    r_root = client.get("/")
    assert r_root.status_code == 200
    assert r_root.json()["docs"] == "/docs"

    r_health = client.get("/api/v1/health")
    assert r_health.status_code == 200
    assert "X-Request-ID" in r_health.headers
    assert "X-Process-Time-Ms" in r_health.headers

    data = r_health.json()
    assert data["status"] == "ok"
    assert data["database_ok"] is True
    assert data["llm_reachable"] is True
    assert data["knowledge_base"]["obd_codes"] >= 3100
    assert data["knowledge_base"]["engines"] >= 30000
    assert data["knowledge_base"]["tr_cases"] >= 90
    assert data["knowledge_base"]["tr_motor_families"] >= 30


def test_garage_vehicle_crud_and_catalog(client: TestClient):
    # Katalog arama
    makes = client.get("/api/v1/garage/catalog/makes", params={"q": "volks"})
    assert makes.status_code == 200
    assert "Volkswagen" in makes.json()["makes"]

    models = client.get("/api/v1/garage/catalog/models", params={"make": "Volkswagen", "q": "golf"})
    assert models.status_code == 200
    assert any("Golf" in m for m in models.json()["models"])

    # Araç oluştur
    create_resp = client.post(
        "/api/v1/garage/vehicles",
        json={
            "nickname": "Günlük Golf",
            "make": "Volkswagen",
            "model": "Golf",
            "year": 2018,
            "engine": "1.4 TSI",
            "fuel_type": "Benzinli",
            "transmission": "Manuel",
            "mileage_km": 98000,
        },
    )
    assert create_resp.status_code == 201
    vehicle = create_resp.json()
    vid = vehicle["id"]
    assert vehicle["make"] == "Volkswagen"

    # Listele & tekil getir
    assert len(client.get("/api/v1/garage/vehicles").json()) == 1
    assert client.get(f"/api/v1/garage/vehicles/{vid}").json()["nickname"] == "Günlük Golf"

    # Güncelle
    patch_resp = client.patch(f"/api/v1/garage/vehicles/{vid}", json={"mileage_km": 102500})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["mileage_km"] == 102500

    # Sil & 404 kontrolü
    assert client.delete(f"/api/v1/garage/vehicles/{vid}").status_code == 204
    assert client.get(f"/api/v1/garage/vehicles/{vid}").status_code == 404


def test_obd_lookup_and_elm327_analyze(client: TestClient):
    # Tekil kod arama
    r = client.get("/api/v1/obd/p0420")
    assert r.status_code == 200
    assert r.json()["code"] == "P0420"
    assert r.json()["description_tr"]

    assert client.get("/api/v1/obd/P9999").status_code == 404

    # Boş gövde -> 422
    assert client.post("/api/v1/obd/analyze", json={}).status_code == 422

    # DSG DQ200 çoklu OBD + canlı PID kritik analizi
    scan_resp = client.post(
        "/api/v1/obd/analyze",
        json={
            "codes": ["P17BF", "P189C"],
            "vehicle_text": "2016 Skoda Octavia 1.6 TDI DSG",
            "live_pids": {"dsg_mechatronic_bar": 26},
            "include_ai_explanation": True,
        },
    )
    assert scan_resp.status_code == 200
    body = scan_resp.json()
    assert body["scan_id"] is not None
    assert body["emergency_level"] == "red"
    assert body["can_drive"] is False
    assert len(body["correlations"]) == 1
    assert any("26 bar" in p for p in body["pid_findings"])
    assert body["ai_explanation"] is not None

    # Benzinli araçta dizel P2002 uyumsuzluk kontrolü
    mismatch_resp = client.post(
        "/api/v1/obd/analyze",
        json={
            "codes": ["P2002"],
            "vehicle_text": "2018 Volkswagen Golf 1.4 TSI Benzinli",
            "include_ai_explanation": False,
        },
    )
    assert mismatch_resp.status_code == 200
    assert mismatch_resp.json()["fuel_mismatch"] is True

    # Tarama geçmişi kayıtlı mı?
    scans = client.get("/api/v1/obd/scans").json()
    assert len(scans) == 2


def test_chat_sync_with_garage_vehicle_and_multi_turn_memory(client: TestClient):
    # Garaja benzinli Golf ekle
    veh = client.post(
        "/api/v1/garage/vehicles",
        json={"make": "Volkswagen", "model": "Golf", "year": 2018, "engine": "1.4 TSI", "fuel_type": "Benzinli"},
    ).json()

    # Tur 1: Kullanıcı araç adını tekrar yazmadan sadece P2002 sorar -> garaj profili otomatik yakıt uyumsuzluğu yakalar!
    r1 = client.post(
        "/api/v1/chat",
        json={
            "message": "Arıza cihazında P2002 kodu çıktı, DPF temizletmeli miyim?",
            "vehicle_id": veh["id"],
            "include_rag_context": True,
        },
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["diagnostics"]["fuel_mismatch"] is True
    assert "uyumsuzdur" in d1["answer"].lower()
    sid = d1["session_id"]

    # Tur 2: Aynı oturumda başka markaya geçiş (Mercedes 1.6 dizel zincir -> Kırmızı)
    r2 = client.post(
        "/api/v1/chat",
        json={
            "session_id": sid,
            "message": "Bir de arkadaşımın 2020 Mercedes C200d 1.6 dizel aracı soğukken zincir sesi yapıyor",
        },
    )
    assert r2.status_code == 200
    assert r2.json()["diagnostics"]["emergency_level"] == "red"
    assert "OM626" in (r2.json()["diagnostics"]["matched_engine_family"] or "")

    # Tur 3: Markasız kısa takip -> eski garaj aracı (Golf) geri dönmemeli, Mercedes Kırmızı korunmalı!
    r3 = client.post(
        "/api/v1/chat",
        json={"session_id": sid, "message": "Peki bu hâlde sanayiye kadar yavaşça sürebilir miyim?"},
    )
    assert r3.status_code == 200
    assert r3.json()["diagnostics"]["emergency_level"] == "red"
    assert r3.json()["diagnostics"]["can_drive"] is False
    assert r3.json()["diagnostics"]["fuel_mismatch"] is False

    # Oturum geçmişinde 6 mesaj (3 user + 3 assistant) kalıcı olmalı
    detail = client.get(f"/api/v1/sessions/{sid}").json()
    assert len(detail["messages"]) == 6

    sessions = client.get("/api/v1/sessions").json()
    assert sessions[0]["message_count"] == 6

    # Oturumu sil
    assert client.delete(f"/api/v1/sessions/{sid}").status_code == 204
    assert client.get(f"/api/v1/sessions/{sid}").status_code == 404


def test_chat_sse_streaming_emits_meta_tokens_done(client: TestClient):
    with client.stream(
        "POST",
        "/api/v1/chat/stream",
        json={"message": "Kırmızı yağ lambası yandı, servise kadar sürebilir miyim?"},
    ) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        raw = "".join(resp.iter_text())

    events = []
    for block in raw.strip().split("\n\n"):
        lines = block.splitlines()
        ev = lines[0].replace("event:", "").strip()
        payload = json.loads(lines[1].replace("data:", "", 1).strip())
        events.append((ev, payload))

    event_names = [e[0] for e in events]
    assert event_names[0] == "meta"
    assert "token" in event_names
    assert event_names[-1] == "done"

    meta = events[0][1]
    assert meta["diagnostics"]["emergency_level"] == "red"
    assert meta["diagnostics"]["can_drive"] is False

    # Akış tamamlandığında DB'ye kaydedilmiş olmalı
    sid = meta["session_id"]
    sess = client.get(f"/api/v1/sessions/{sid}").json()
    assert len(sess["messages"]) == 2


def test_api_key_guard_and_rate_limit_and_llm_503(shared_rag: RAGService):
    with tempfile.TemporaryDirectory() as tmpdir:
        settings = Settings(
            app_env="test",
            clean_data_dir=str(CLEAN_DATA_DIR),
            database_path=str(Path(tmpdir) / "sec.db"),
            api_key="gizli-test-anahtari",
            rate_limit_per_minute=2,
        )
        failing_llm = FakeLLMProvider(fail=True)
        app = create_app(settings=settings, llm_provider=failing_llm, rag_service=shared_rag)

        with TestClient(app) as c:
            # Health anahtarsız açık
            assert c.get("/api/v1/health").status_code == 200

            # Korunan uç nokta anahtarsız 401
            assert c.get("/api/v1/garage/vehicles").status_code == 401

            # Doğru anahtarla 200
            headers = {"X-API-Key": "gizli-test-anahtari"}
            assert c.get("/api/v1/garage/vehicles", headers=headers).status_code == 200

            # 3. istek rate limit -> 429
            r_limit = c.get("/api/v1/garage/vehicles", headers=headers)
            assert r_limit.status_code == 429
            assert "Retry-After" in r_limit.headers

    # LLM çevrimdışıyken 503 + yine de doğrulanmış RAG teşhis kartı dönmeli
    with tempfile.TemporaryDirectory() as tmpdir:
        settings = Settings(
            app_env="test",
            clean_data_dir=str(CLEAN_DATA_DIR),
            database_path=str(Path(tmpdir) / "down.db"),
            rate_limit_per_minute=50,
        )
        app = create_app(settings=settings, llm_provider=FakeLLMProvider(fail=True), rag_service=shared_rag)
        with TestClient(app) as c:
            r503 = c.post("/api/v1/chat", json={"message": "Fren tutmuyor"})
            assert r503.status_code == 503
            detail = r503.json()["detail"]
            assert detail["diagnostics"]["emergency_level"] == "red"
            assert detail["diagnostics"]["can_drive"] is False
            assert "Fren" in detail["rag_context"]
            # Başarısız ilk istek DB'de boş oturum veya yarım user mesajı bırakmamalı!
            assert c.get("/api/v1/sessions").json() == []


def test_elm327_stft_and_ltft_together_detects_critical_ltft(client: TestClient):
    resp = client.post(
        "/api/v1/obd/analyze",
        json={
            "codes": ["P0171"],
            "vehicle_text": "2015 Opel Astra 1.4 Turbo Benzinli",
            "live_pids": {"stft_pct": 2.0, "ltft_pct": 21.0},
            "include_ai_explanation": False,
        },
    )
    assert resp.status_code == 200
    findings = resp.json()["pid_findings"]
    assert any("LTFT" in f and "+%21.0" in f for f in findings)


def test_llm_503_and_stream_error_leave_no_orphan_user_messages(shared_rag: RAGService):
    with tempfile.TemporaryDirectory() as tmpdir:
        settings = Settings(
            app_env="test",
            clean_data_dir=str(CLEAN_DATA_DIR),
            database_path=str(Path(tmpdir) / "orphan.db"),
            rate_limit_per_minute=100,
        )
        llm = FakeLLMProvider(fail=False)
        app = create_app(settings=settings, llm_provider=llm, rag_service=shared_rag)
        with TestClient(app) as c:
            # 1. Başarılı ilk tur -> 2 mesaj (1 user + 1 assistant)
            r1 = c.post("/api/v1/chat", json={"message": "2018 Golf 1.4 TSI P0171 çıktı"})
            assert r1.status_code == 200
            sid = r1.json()["session_id"]

            # 2. LLM geçici olarak düşsün -> sync 503 yarım user bırakmamalı
            llm.fail = True
            r_fail = c.post("/api/v1/chat", json={"session_id": sid, "message": "Devam edeyim mi?"})
            assert r_fail.status_code == 503
            msgs_after_503 = c.get(f"/api/v1/sessions/{sid}").json()["messages"]
            assert len(msgs_after_503) == 2
            assert [m["role"] for m in msgs_after_503] == ["user", "assistant"]

            # 3. SSE akışı yarıda kopunca da yarım user bırakmamalı
            with c.stream("POST", "/api/v1/chat/stream", json={"session_id": sid, "message": "Tekrar dene"}) as sr:
                raw = "".join(sr.iter_text())
            assert "event: error" in raw
            msgs_after_stream_err = c.get(f"/api/v1/sessions/{sid}").json()["messages"]
            assert len(msgs_after_stream_err) == 2

            # 4. LLM geri geldiğinde temiz user/assistant sırası bozulmadan devam etmeli
            llm.fail = False
            r_ok = c.post("/api/v1/chat", json={"session_id": sid, "message": "Şimdi dene"})
            assert r_ok.status_code == 200
            msgs_final = c.get(f"/api/v1/sessions/{sid}").json()["messages"]
            assert [m["role"] for m in msgs_final] == ["user", "assistant", "user", "assistant"]


def test_long_session_returns_most_recent_tail_messages(client: TestClient):
    db = client.app.state.db
    sess = db.create_session(title="Uzun Sohbet")
    for i in range(1, 61):  # 60 tur = 120 mesaj (> 100 default limit)
        db.add_turn(
            session_id=sess["id"],
            user_content=f"Soru {i}",
            assistant_content=f"Cevap {i}",
        )

    # list_messages (limit=100) son 100 mesajı (11..60) kronolojik sırada vermeli
    msgs = db.list_messages(sess["id"], limit=100)
    assert len(msgs) == 100
    assert msgs[0]["content"] == "Soru 11"
    assert msgs[-1]["content"] == "Cevap 60"

    # list_recent_messages(limit=6) son 3 turu (58..60) kronolojik sırada vermeli
    tail = db.list_recent_messages(sess["id"], limit=6)
    assert [m["content"] for m in tail] == [
        "Soru 58", "Cevap 58", "Soru 59", "Cevap 59", "Soru 60", "Cevap 60"
    ]

