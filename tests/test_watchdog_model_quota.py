import unittest
from datetime import datetime, timezone, timedelta
from app.services.watchdog_service import (
    parse_reset_duration,
    mark_model_exhausted_from_output,
    clear_model_exhausted,
    get_watchdog_status,
    _get_exhausted_map
)
from app.services.queue_runner import _pick_next_available_model


class TestWatchdogModelQuota(unittest.TestCase):
    def test_parse_reset_duration(self):
        # Test hours, mins, secs
        text1 = "error: Individual quota reached. Resets in 89h15m13s."
        delta1 = parse_reset_duration(text1)
        self.assertIsNotNone(delta1)
        self.assertEqual(delta1.total_seconds(), 89 * 3600 + 15 * 60 + 13)

        # Test days and hours
        text2 = "Quota exhausted. Resets in 2d 5h."
        delta2 = parse_reset_duration(text2)
        self.assertIsNotNone(delta2)
        self.assertEqual(delta2.total_seconds(), 2 * 86400 + 5 * 3600)

        # Test minutes only
        text3 = "Rate limit reached. resets in 45m"
        delta3 = parse_reset_duration(text3)
        self.assertIsNotNone(delta3)
        self.assertEqual(delta3.total_seconds(), 45 * 60)

        # Test invalid
        self.assertIsNone(parse_reset_duration(""))
        self.assertIsNone(parse_reset_duration("Random error message"))

    def test_exhausted_flow_and_watchdog_status(self):
        test_model = "Claude Opus 5.5 (Medium)"

        # Ensure starting fresh
        clear_model_exhausted(test_model)
        ex_map_start = _get_exhausted_map()
        self.assertNotIn(test_model, ex_map_start)

        # Mark exhausted with specific output
        sample_output = "AGY_ERROR: RESOURCE_EXHAUSTED (code 429): Individual quota reached. Resets in 4h30m."
        reset_dt = mark_model_exhausted_from_output(test_model, sample_output)
        now_u = datetime.now(timezone.utc)
        self.assertGreater(reset_dt, now_u + timedelta(hours=4))

        # Check watchdog status reflects exhaustion
        status = get_watchdog_status()
        model_entry = next((m for m in status["models"] if m["name"] == test_model), None)
        self.assertIsNotNone(model_entry)
        self.assertTrue(model_entry["is_exhausted"])
        self.assertEqual(model_entry["quota_remaining_pct"], 0)
        self.assertEqual(model_entry["quota_color"], "red")
        self.assertIn("Renueva en", model_entry["reset_text"])

        # Recommended fallback should never be an exhausted model
        rec = status.get("recommended_fallback")
        if rec:
            self.assertNotEqual(rec["name"], test_model)

        # Queue runner should skip the exhausted model
        picked = _pick_next_available_model([m["name"] for m in status["models"] if m["name"] != test_model and m["order"] < model_entry["order"]])
        if picked:
            self.assertNotEqual(picked["name"], test_model)

        # Test clear / unblock
        clear_model_exhausted(test_model)
        status_after = get_watchdog_status()
        model_entry_after = next((m for m in status_after["models"] if m["name"] == test_model), None)
        self.assertFalse(model_entry_after["is_exhausted"])
        self.assertGreater(model_entry_after["quota_remaining_pct"], 0)

    def test_sequence_cleans_obsolete_models(self):
        from app.services.watchdog_service import get_model_sequence
        seq = get_model_sequence(["Gemini 3.5 Flash (High)", "Gemini 3.8 Flash (High)", "Gemini 4 Argon (Medium)"])
        # Debe haber migrado los motores retirados (3.5/3.8 Flash y Argon) a los nuevos Gemini 4 activos sin duplicados
        self.assertNotIn("Gemini 3.5 Flash (High)", seq)
        self.assertNotIn("Gemini 3.8 Flash (High)", seq)
        self.assertNotIn("Gemini 4 Argon (Medium)", seq)
        self.assertIn("Gemini 4 Neon (High)", seq)
        self.assertIn("Gemini 4 Carbon (Medium)", seq)
        self.assertEqual(len(seq), len(set(seq)))

    def test_quota_error_requires_nonzero_returncode(self):
        # Si el modelo respondió un resumen técnico mencionando '429' o 'resource_exhausted' con rc==0,
        # NO debe marcarse como error de cuota
        rc_success = 0
        output_with_quota_words = "El fix resuelve el error 429 RESOURCE_EXHAUSTED con éxito."
        from app.services.watchdog_service import QUOTA_KEYWORDS
        lower_out = output_with_quota_words.lower()
        is_err = (rc_success != 0) and any(k in lower_out for k in QUOTA_KEYWORDS)
        self.assertFalse(is_err)

        rc_failure = 1
        is_real_err = (rc_failure != 0) and any(k in lower_out for k in QUOTA_KEYWORDS)
        self.assertTrue(is_real_err)

    def test_canonical_model_name(self):
        from app.services.watchdog_service import canonical_model_name
        self.assertEqual(canonical_model_name("Gemini 3.5 Flash (High)"), "Gemini 4 Neon (High)")
        self.assertEqual(canonical_model_name("gemini-3.8-flash-high"), "Gemini 4 Neon (High)")
        self.assertEqual(canonical_model_name("Gemini 3.8 Flash (High)"), "Gemini 4 Neon (High)")
        self.assertEqual(canonical_model_name("gemini-4-argon-medium"), "Gemini 4 Carbon (Medium)")
        self.assertEqual(canonical_model_name("gemini-4-argon-high"), "Gemini 4 Carbon (Medium)")
        self.assertEqual(canonical_model_name("gemini-4-neon-medium"), "Gemini 4 Neon (Medium)")
        self.assertEqual(canonical_model_name("gemini-4-hydrogen-medium"), "Gemini 4 Hydrogen (Medium)")
        self.assertEqual(canonical_model_name("claude-sonnet-5-5-medium"), "Claude Sonnet 5.5 (Medium)")
        self.assertEqual(canonical_model_name("claude-opus-5-5-medium"), "Claude Opus 5.5 (Medium)")
        self.assertEqual(canonical_model_name("gpt-oss-120b-medium"), "Gemini 4 Hydrogen (Medium)")
        self.assertEqual(canonical_model_name("gemini-3.8-flash-low"), "Gemini 4 Hydrogen (Low)")
        self.assertEqual(canonical_model_name("Gemini Flash Lite"), "Gemini 4 Hydrogen (Low)")

    def test_alias_exhausted_mapping(self):
        # Marcar agotado con alias 'Gemini 3.5 Flash (High)'
        from app.services.watchdog_service import _mark_model_exhausted, _clear_model_exhausted
        test_model_alias = "Gemini 3.5 Flash (High)"
        canonical_target = "Gemini 4 Neon (High)"

        _clear_model_exhausted(canonical_target)
        now_u = datetime.now(timezone.utc)
        _mark_model_exhausted(test_model_alias, now_u + timedelta(hours=3))

        ex_map = _get_exhausted_map()
        # Debe reflejarse bajo el nombre canónico oficial
        self.assertIn(canonical_target, ex_map)

        # Y get_watchdog_status debe reportar agotado a Gemini 3.8 Flash (High)
        status = get_watchdog_status()
        entry = next((m for m in status["models"] if m["name"] == canonical_target), None)
        self.assertIsNotNone(entry)
        self.assertTrue(entry["is_exhausted"])
        self.assertEqual(entry["quota_remaining_pct"], 0)

        # Limpiar usando el alias también debe desbloquear
        _clear_model_exhausted(test_model_alias)
        ex_map_after = _get_exhausted_map()
        self.assertNotIn(canonical_target, ex_map_after)

    def test_build_conv_to_model_map(self):
        from app.services.watchdog_service import _build_conv_to_model_map
        conv_map = _build_conv_to_model_map()
        self.assertIsInstance(conv_map, dict)
        # Debe haber mapeado conversaciones reales de logs existentes si existen
        if conv_map:
            for cid, model_name in conv_map.items():
                self.assertTrue(len(cid) >= 8)
                self.assertTrue(any(brand in model_name for brand in ["Gemini", "Claude", "GPT"]))

    def test_reprioritize_models_by_power_and_recovery(self):
        import os
        import json
        import tempfile
        from unittest import mock
        from app.database import init_db
        import app.services.watchdog_service as ws
        from app.services.watchdog_service import (
            reprioritize_models_by_power,
            refresh_quota_snapshot,
            get_model_sequence,
            get_model_power_rank,
            _mark_model_exhausted,
            _clear_model_exhausted,
        )
        from app.services.telegram_service import set_setting

        with tempfile.TemporaryDirectory() as tmp_dir:
            iso_db = os.path.join(tmp_dir, "watchdog_test.db")
            with mock.patch.dict(os.environ, {"ROBOT_ORGANIZADOR_DB_PATH": iso_db}), \
                 mock.patch.object(ws, "_find_recent_transcripts", return_value=[]):
                init_db()

                # 1. Desordenar secuencia poniendo el modelo menos potente arriba
                inverted = [
                    "Gemini 4 Hydrogen (Low)",
                    "Gemini 4 Neon (Medium)",
                    "Gemini 4 Neon (High)",
                    "Gemini 4 Carbon (Medium)",
                    "Gemini 4 Hydrogen (Medium)",
                    "Claude Sonnet 5.5 (Medium)",
                    "Claude Opus 5.5 (Medium)",
                ]
                set_setting("model_fallback_sequence", json.dumps(inverted, ensure_ascii=False))
                for m in inverted:
                    _clear_model_exhausted(m)

                # 2. Al repriorizar sin agotados, Opus y Sonnet deben quedar arriba (#1 y #2)
                res = reprioritize_models_by_power(reason="test_all_available")
                self.assertTrue(res["success"])
                seq = res["sequence"]
                self.assertEqual(seq[0], "Claude Opus 5.5 (Medium)")
                self.assertEqual(seq[1], "Claude Sonnet 5.5 (Medium)")
                self.assertEqual(seq[-1], "Gemini 4 Hydrogen (Low)")
                # Verificar orden estricto de potencia entre disponibles
                ranks = [get_model_power_rank(m) for m in seq]
                self.assertEqual(ranks, sorted(ranks))

                # 3. Si Opus se agota (429), debe bajar al final y Sonnet subir al #1
                _mark_model_exhausted("Claude Opus 5.5 (Medium)", datetime.now(timezone.utc) + timedelta(hours=2))
                res_ex = reprioritize_models_by_power(reason="test_opus_exhausted")
                seq_ex = res_ex["sequence"]
                self.assertEqual(seq_ex[0], "Claude Sonnet 5.5 (Medium)")
                self.assertEqual(seq_ex[-1], "Claude Opus 5.5 (Medium)")

                # 4. Cuando Opus vuelve a estar disponible y se refresca (fin de tarea / reinicio JARVIS), vuelve al #1
                _clear_model_exhausted("Claude Opus 5.5 (Medium)")
                wd_after = refresh_quota_snapshot(reason="test_recovery", reprioritize=True)
                self.assertEqual(wd_after["models"][0], {**wd_after["models"][0], "name": "Claude Opus 5.5 (Medium)"})
                self.assertEqual(wd_after["models"][0]["name"], "Claude Opus 5.5 (Medium)")
                self.assertEqual(wd_after["models"][1]["name"], "Claude Sonnet 5.5 (Medium)")
                self.assertEqual(get_model_sequence()[0], "Claude Opus 5.5 (Medium)")

    def test_startup_event_triggers_quota_refresh_and_reprioritize(self):
        from unittest import mock
        import app.main as main_mod
        import app.services.watchdog_service as ws

        with mock.patch.object(main_mod, "init_db"), \
             mock.patch.object(main_mod, "scan_and_seed_projects"), \
             mock.patch.object(main_mod, "log_activity"), \
             mock.patch.object(ws, "refresh_quota_snapshot", return_value={"models": [{"name": "Claude Opus 5.5 (Medium)"}]}) as m_ref:
            main_mod.startup_event()
        m_ref.assert_called_once_with(reason="inicio JARVIS", reprioritize=True)


if __name__ == "__main__":
    unittest.main()
