import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from legendas_pro.cleaner import clean_text
from legendas_pro.config_loader import (
    DEFAULT_ACCENTS,
    DEFAULT_ES,
    DEFAULT_PTES,
    load_accent_map,
    load_pairs_file,
)
from legendas_pro.formatter import FormatConfig, wrap_text
from legendas_pro.glossary import build_replacer, filter_safe_ptes
from legendas_pro.pipeline import ReviewOptions, review_srt
from legendas_pro.spanish import process_sentences, restore_accents
from legendas_pro.srt import dump_srt, parse_srt


class SrtTests(unittest.TestCase):
    def test_roundtrip_preserves_timing(self):
        content = (
            "1\n00:00:01,000 --> 00:00:02,500\nHola\n\n"
            "2\n00:00:02,500 --> 00:00:04,000\nMundo\n"
        )
        cues = parse_srt(content)
        self.assertEqual(len(cues), 2)
        self.assertEqual(cues[0].start_ms, 1000)
        self.assertEqual(cues[0].end_ms, 2500)
        self.assertEqual(cues[1].text, "Mundo")
        out = dump_srt(cues)
        self.assertIn("00:00:01,000 --> 00:00:02,500", out)

    def test_accepts_dot_milliseconds(self):
        cues = parse_srt("1\n00:00:01.000 --> 00:00:02.000\nHola\n")
        self.assertEqual(cues[0].end_ms, 2000)


class CleanerTests(unittest.TestCase):
    def test_spacing_and_punct(self):
        self.assertEqual(clean_text("hola   ,  mundo"), "hola, mundo")

    def test_stutter(self):
        self.assertEqual(clean_text("vamos a a mezclar"), "vamos a mezclar")

    def test_ellipsis_and_repeat(self):
        self.assertEqual(clean_text("espera.... ya!!"), "espera... ya!")


class SpanishTests(unittest.TestCase):
    def test_inverted_question(self):
        self.assertEqual(process_sentences("estan listos?"),
                         "¿Estan listos?")

    def test_inverted_exclamation(self):
        self.assertEqual(process_sentences("que bonito!"), "¡Que bonito!")

    def test_capitalize_each_sentence(self):
        self.assertEqual(process_sentences("hola. adios."), "Hola. Adios.")

    def test_ellipsis_not_a_sentence_break(self):
        out = process_sentences("espera... ya viene.")
        self.assertEqual(out, "Espera... ya viene.")

    def test_accents(self):
        amap = {"tambien": "también", "atencion": "atención"}
        self.assertEqual(restore_accents("tambien atencion", amap),
                         "también atención")

    def test_accent_keeps_capitalization(self):
        amap = {"tambien": "también"}
        self.assertEqual(restore_accents("Tambien", amap), "También")


class GlossaryTests(unittest.TestCase):
    def test_replace_phrase(self):
        repl = build_replacer([("porta-vela", "portavelas")])
        out, n = repl("el porta-vela bonito")
        self.assertEqual(out, "el portavelas bonito")
        self.assertEqual(n, 1)

    def test_filter_ambiguous(self):
        pairs = [("forma", "molde"), ("gesso", "yeso")]
        safe = filter_safe_ptes(pairs)
        self.assertIn(("gesso", "yeso"), safe)
        self.assertNotIn(("forma", "molde"), safe)


class FormatterTests(unittest.TestCase):
    def test_wrap_two_lines(self):
        cfg = FormatConfig(max_cpl=20, max_lines=2)
        out = wrap_text("uno dos tres cuatro cinco seis", cfg)
        self.assertEqual(len(out.split("\n")), 2)
        for line in out.split("\n"):
            self.assertLessEqual(len(line), 20)

    def test_short_stays_one_line(self):
        cfg = FormatConfig(max_cpl=42)
        self.assertEqual(wrap_text("corto", cfg), "corto")


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.opts = ReviewOptions(
            mode="rules",
            es_pairs=load_pairs_file(DEFAULT_ES),
            ptes_pairs=filter_safe_ptes(load_pairs_file(DEFAULT_PTES)),
            accent_map=load_accent_map(DEFAULT_ACCENTS),
        )

    def test_full_review(self):
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(here, "examples", "exemplo_capcut.srt")) as fh:
            content = fh.read()
        result = review_srt(content, self.opts)
        cues = result.cues
        self.assertEqual(len(cues), 7)
        self.assertEqual(cues[0].text, "Hola a todos.")
        self.assertEqual(cues[1].text, "¿Están listos?")
        self.assertIn("yeso", cues[2].text)
        self.assertTrue(cues[2].text.startswith("Hoy"))
        self.assertTrue(cues[3].text.startswith("¡"))
        self.assertTrue(cues[4].text.startswith("Esperen un momento..."))
        self.assertIn("ambién", cues[5].text)  # "También" (capitalizado)
        self.assertIn("atención", cues[5].text)
        self.assertIn("después", cues[6].text)
        self.assertNotIn(" a a ", cues[6].text)

    def test_timings_unchanged(self):
        content = "1\n00:00:01,000 --> 00:00:03,000\nhola mundo\n"
        result = review_srt(content, self.opts)
        self.assertEqual(result.cues[0].start_ms, 1000)
        self.assertEqual(result.cues[0].end_ms, 3000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
