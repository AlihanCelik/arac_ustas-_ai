from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.app.core.config import ROOT_DIR
from backend.app.schemas.chat import DiagnosticsMeta
from backend.app.schemas.obd import LivePIDInput, OBDCodeDetail
from backend.app.schemas.system import KnowledgeBaseStats

SCRIPTS_DIR = str(ROOT_DIR / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from arac_ustasi_rag import (  # noqa: E402
    AracUstasiRAG,
    SISTEM_PROMPT_V2,
    YAKIT_TR,
    canli_pid_analiz,
    coklu_obd_korelasyon_bul,
    kelimeler,
    norm,
)


def format_vehicle_prefix(vehicle: Optional[Dict[str, Any]]) -> str:
    """Garaj aracını RAG'ın doğal okuyacağı kısa araç başlığına çevirir."""
    if not vehicle:
        return ""
    parts: List[str] = []
    if vehicle.get("year"):
        parts.append(str(vehicle["year"]))
    if vehicle.get("make"):
        parts.append(str(vehicle["make"]))
    if vehicle.get("model"):
        parts.append(str(vehicle["model"]))
    if vehicle.get("engine"):
        parts.append(str(vehicle["engine"]))
    if vehicle.get("fuel_type"):
        parts.append(str(vehicle["fuel_type"]))
    if vehicle.get("transmission"):
        parts.append(str(vehicle["transmission"]))
    return " ".join(parts).strip()


def format_live_pids_text(live_pids: Optional[LivePIDInput]) -> str:
    """Yapılandırılmış ELM327 PID değerlerini RAG PID analiz motorunun okuyacağı metne çevirir."""
    if not live_pids:
        return ""
    parcalar: List[str] = []
    if live_pids.battery_voltage_v is not None:
        if live_pids.engine_running:
            parcalar.append(f"motor çalışırken akü şarj voltajı {live_pids.battery_voltage_v}V ölçülüyor")
        else:
            parcalar.append(f"stop halinde akü voltajı {live_pids.battery_voltage_v}V ölçülüyor")
    if live_pids.coolant_temp_c is not None:
        parcalar.append(f"motor soğutma suyu sıcaklığı {live_pids.coolant_temp_c} derece")
    if live_pids.stft_pct is not None:
        sign = "+" if live_pids.stft_pct > 0 else ""
        parcalar.append(f"STFT {sign}{live_pids.stft_pct}%")
    if live_pids.ltft_pct is not None:
        sign = "+" if live_pids.ltft_pct > 0 else ""
        parcalar.append(f"LTFT {sign}{live_pids.ltft_pct}%")
    if live_pids.dpf_diff_pressure_mbar is not None:
        parcalar.append(f"DPF fark basıncı {live_pids.dpf_diff_pressure_mbar} mbar")
    if live_pids.dsg_mechatronic_bar is not None:
        parcalar.append(f"DSG mekatronik hidrolik basıncı {live_pids.dsg_mechatronic_bar} bar")
    return ", ".join(parcalar)


def extract_diagnostics_meta(
    query_text: str,
    rag_context: str,
    obd_codes: List[str],
    correlations: List[str],
    pid_findings: List[str],
) -> DiagnosticsMeta:
    """RAG bağlamından istemci arayüzü için kesin yapılandırılmış teşhis kartı çıkarır."""
    rag_blocks = [line.strip() for line in rag_context.splitlines() if line.strip().startswith("[")]
    fuel_mismatch = "KRİTİK UYUMSUZLUK UYARISI" in rag_context
    needs_clarification = "[BELİRSİZ SORU" in rag_context

    emergency_level = "unknown"
    can_drive: Optional[bool] = None

    if "Acil Durum: Kırmızı" in rag_context or "Yola Devam: Hayır" in rag_context:
        if "Acil Durum: Kırmızı" in rag_context:
            emergency_level = "red"
        elif "Acil Durum: Sarı" in rag_context:
            emergency_level = "yellow"
        else:
            emergency_level = "red"
        can_drive = False
    elif "Acil Durum: Sarı" in rag_context:
        emergency_level = "yellow"
        can_drive = True
    elif "Acil Durum: Yeşil" in rag_context:
        emergency_level = "green"
        can_drive = True
    elif fuel_mismatch:
        emergency_level = "yellow"
        can_drive = True

    matched_vehicle = None
    m_veh = re.search(r"^- Araç:\s*(.+)$", rag_context, re.MULTILINE)
    if m_veh:
        matched_vehicle = m_veh.group(1).strip()

    matched_family = None
    m_fam = re.search(r"^- Aile:\s*(.+)$", rag_context, re.MULTILINE)
    if m_fam:
        matched_family = m_fam.group(1).strip()

    return DiagnosticsMeta(
        emergency_level=emergency_level,
        can_drive=can_drive,
        fuel_mismatch=fuel_mismatch,
        needs_clarification=needs_clarification,
        obd_codes=obd_codes,
        correlations=correlations,
        pid_findings=pid_findings,
        matched_vehicle=matched_vehicle,
        matched_engine_family=matched_family,
        rag_blocks=rag_blocks,
    )


class RAGService:
    """
    Faz 1 AracUstasiRAG çekirdeğinin API servis sarmalayıcısı.
    Tek seferde belleğe yüklenir; katalog sorguları, OBD araması ve çok turlu bağlam üretimini sağlar.
    """

    def __init__(self, clean_dir: str, ollama_url: str):
        self.engine = AracUstasiRAG(clean_dir=clean_dir, ollama_url=ollama_url)
        self.system_prompt = SISTEM_PROMPT_V2
        self._catalog_makes: List[str] = sorted({e["make"] for e in self.engine.engines if e.get("make")})
        self._catalog_models: Dict[str, List[str]] = {}
        for e in self.engine.engines:
            mk = e.get("make")
            mdl = e.get("model")
            if mk and mdl:
                self._catalog_models.setdefault(mk.lower(), set()).add(mdl)
        self._catalog_models = {k: sorted(v) for k, v in self._catalog_models.items()}

    def stats(self) -> KnowledgeBaseStats:
        v = self.engine.vektor
        return KnowledgeBaseStats(
            obd_codes=len(self.engine.obd_map),
            engines=len(self.engine.engines),
            tr_cases=len(self.engine.tr_uzman.get("sanayi_vakalari", [])),
            tr_motor_families=len(self.engine.tr_uzman.get("motor_aileleri", [])),
            tr_recalls=len(self.engine.recalls),
            vector_search_active=bool(v.hazir),
            vector_provider=v.provider if v.hazir else None,
            vector_model=v.model if v.hazir else None,
            vector_dim=v.dim if v.hazir else None,
        )

    def lookup_obd(self, code: str) -> Optional[OBDCodeDetail]:
        item = self.engine.obd_map.get(code.strip().upper())
        if not item:
            return None
        fc = item.get("fuel_compatibility", "all")
        return OBDCodeDetail(
            code=item["code"],
            code_type=item.get("code_type", "generic"),
            fuel_compatibility=fc,
            fuel_compatibility_tr=YAKIT_TR.get(fc, fc),
            description_en=item["description_en"],
            description_tr=item.get("description_tr"),
        )

    def list_makes(self, query: Optional[str] = None) -> List[str]:
        if not query:
            return self._catalog_makes
        q = norm(query)
        return [m for m in self._catalog_makes if q in norm(m)]

    def list_models(self, make: str, query: Optional[str] = None) -> List[str]:
        models = self._catalog_models.get(make.strip().lower(), [])
        if not query:
            return models
        q = norm(query)
        return [m for m in models if q in norm(m)]

    def detect_make(self, text: str) -> Optional[str]:
        return self.engine.marka_bul(norm(text))

    def build_enriched_query(
        self,
        message: str,
        vehicle: Optional[Dict[str, Any]] = None,
        obd_codes: Optional[List[str]] = None,
        live_pids: Optional[LivePIDInput] = None,
    ) -> str:
        """Garaj aracı, ELM327 OBD kodları ve canlı PID değerlerini soruya temiz şekilde ekler."""
        parts: List[str] = []

        # Kullanıcı mesajında farklı bir marka açıkça geçiyorsa garaj aracını karıştırma
        msg_make = self.detect_make(message)
        if vehicle:
            veh_make = self.detect_make(vehicle.get("make", ""))
            if not msg_make or (veh_make and msg_make == veh_make):
                prefix = format_vehicle_prefix(vehicle)
                if prefix:
                    parts.append(f"{prefix} aracım için:")

        parts.append(message.strip())

        if obd_codes:
            clean_codes = [c.strip().upper() for c in obd_codes if c and c.strip()]
            missing = [c for c in clean_codes if c not in message.upper()]
            if missing:
                parts.append(f"(OBD-II kodları: {', '.join(missing)})")

        pid_text = format_live_pids_text(live_pids)
        if pid_text:
            parts.append(f"(Canlı PID verisi: {pid_text})")

        return " ".join(parts).strip()

    def retrieve_for_turn(
        self,
        enriched_query: str,
        previous_user_messages: List[str],
        active_make: Optional[str] = None,
    ) -> Tuple[str, DiagnosticsMeta, Optional[str]]:
        """
        Çok turlu sohbet için marka değişimi korumalı RAG bağlamı + yapılandırılmış teşhis üretir.
        """
        new_make = self.detect_make(enriched_query)
        updated_make = new_make or active_make

        if new_make and active_make and new_make != active_make:
            # Kullanıcı farklı bir markaya geçti -> eski aracın bağlamını sıfırla
            effective_query = enriched_query
            rag_context = self.engine.baglam_olustur(enriched_query)
        else:
            # Sadece aktif markaya ait son kullanıcı mesajlarını birleştir (önceki araç/marka turunu karıştırma)
            relevant_prev: List[str] = []
            for prev_msg in reversed(previous_user_messages):
                pm_make = self.detect_make(prev_msg)
                if pm_make and updated_make and pm_make != updated_make:
                    break
                relevant_prev.append(prev_msg)
                if pm_make and updated_make and pm_make == updated_make:
                    # Aktif aracın ana bağlam turuna ulaşıldı; bundan öncekiler farklı bir araca ait olabilir
                    break
                if len(relevant_prev) >= 2:
                    break
            relevant_prev.reverse()

            if relevant_prev and len(kelimeler(enriched_query)) >= 3:
                single_ctx = self.engine.baglam_olustur(enriched_query)
                if single_ctx and "[BELİRSİZ SORU" not in single_ctx:
                    effective_query = enriched_query
                    rag_context = single_ctx
                else:
                    effective_query = " ".join(relevant_prev + [enriched_query])
                    rag_context = self.engine.baglam_olustur(effective_query)
            elif relevant_prev:
                effective_query = " ".join(relevant_prev + [enriched_query])
                rag_context = self.engine.baglam_olustur(effective_query)
            else:
                effective_query = enriched_query
                rag_context = self.engine.baglam_olustur(enriched_query)

        _, all_codes = self.engine.obd_bul(effective_query)
        correlations = coklu_obd_korelasyon_bul(all_codes)
        pid_findings = canli_pid_analiz(effective_query)

        meta = extract_diagnostics_meta(
            query_text=effective_query,
            rag_context=rag_context,
            obd_codes=all_codes,
            correlations=correlations,
            pid_findings=pid_findings,
        )
        return rag_context, meta, updated_make

    def analyze_obd_scan(
        self,
        codes: List[str],
        vehicle: Optional[Dict[str, Any]] = None,
        vehicle_text: Optional[str] = None,
        symptom_text: Optional[str] = None,
        live_pids: Optional[LivePIDInput] = None,
    ) -> Dict[str, Any]:
        """ELM327 / manuel OBD-II taramasını deterministik olarak çözümler."""
        normalized_codes = sorted({c.strip().upper() for c in codes if c and c.strip()})
        codes_found: List[OBDCodeDetail] = []
        unknown_codes: List[str] = []
        for c in normalized_codes:
            detail = self.lookup_obd(c)
            if detail:
                codes_found.append(detail)
            else:
                unknown_codes.append(c)

        veh_part = format_vehicle_prefix(vehicle) or (vehicle_text or "").strip()
        sym_part = (symptom_text or "").strip()
        pid_part = format_live_pids_text(live_pids)

        query_parts = [p for p in [veh_part, sym_part] if p]
        if normalized_codes:
            query_parts.append(f"OBD-II arıza kodları: {', '.join(normalized_codes)}")
        if pid_part:
            query_parts.append(f"Canlı sensör verileri: {pid_part}")
        query = ". ".join(query_parts) if query_parts else "OBD taraması"

        rag_context = self.engine.baglam_olustur(query)
        correlations = coklu_obd_korelasyon_bul(normalized_codes)
        pid_findings = canli_pid_analiz(query)
        meta = extract_diagnostics_meta(
            query_text=query,
            rag_context=rag_context,
            obd_codes=normalized_codes,
            correlations=correlations,
            pid_findings=pid_findings,
        )
        return {
            "query": query,
            "codes_found": codes_found,
            "unknown_codes": unknown_codes,
            "correlations": correlations,
            "pid_findings": pid_findings,
            "meta": meta,
            "rag_context": rag_context,
        }
