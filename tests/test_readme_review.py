"""Regression coverage for the MENA PayOps README review fixes."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build


class ReadmeReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = build.load_sources(ROOT)
        cls.docs = {}
        for lang, filename in (("en", "README.source.md"), ("ar", "README.ar.source.md")):
            with open(os.path.join(ROOT, "docs", filename), encoding="utf-8") as fh:
                cls.docs[lang] = build.render_readme(cls.src, fh.read(), lang)

    def test_platform_claims_are_qualified_and_linked(self):
        for doc in self.docs.values():
            self.assertIn("Python 3.8/3.12/3.13", doc)
            self.assertIn("Windows", doc)
            self.assertIn("macOS", doc)
            self.assertIn("references/limits.md)", doc)
        self.assertIn("not independently reproduced", self.docs["en"])
        self.assertIn("لم يتم التحقق من التشغيل", self.docs["ar"])
        self.assertNotIn("py -3 -I", self.docs["ar"])

    def test_safety_guidance_is_in_catches_section(self):
        ar = self.docs["ar"].split("## ماذا يلتقط", 1)[1].split("## بداية سريعة", 1)[0]
        for term in ("checkout markup", "بزمن ثابت", "السر الناقص", "refund", "void", "capture", "معرّفاتها الخاصة"):
            self.assertIn(term, ar)

    def test_packaging_development_license_and_navigation_parity(self):
        for doc in self.docs.values():
            self.assertIn("](docs/architecture.svg)", doc)
            self.assertIn("](CONTRIBUTING.md)", doc)
            self.assertIn("[LICENSE](LICENSE)", doc)
        commands = lambda doc: re.findall(r"^python3 .*", doc, re.M)
        self.assertEqual(commands(self.docs["en"]), commands(self.docs["ar"]))
        self.assertEqual(len(re.findall(r"^## ", self.docs["en"], re.M)),
                         len(re.findall(r"^## ", self.docs["ar"], re.M)))

    def test_algorithm_claims_link_implementation_and_fawry_caveat(self):
        for doc in self.docs.values():
            for script in ("paymob_hmac.py", "fawry_signature.py"):
                self.assertIn("](skills/mena-payops/scripts/" + script + ")", doc)
        self.assertIn("secondary-source order, no sandbox confirmation", self.docs["en"])
        self.assertIn("مصدر ثانوي دون تأكيد تجريبي", self.docs["ar"])

    def test_comparison_is_explicitly_documentation_only(self):
        self.assertIn("Documentation-only comparison", self.docs["en"])
        self.assertIn("مقارنة مبنية على الوثائق فقط", self.docs["ar"])
        for doc in self.docs.values():
            self.assertIn("2026-11-14", doc)

    def test_arabic_glosses(self):
        for term in ("صندوق صادر (outbox)", "بلاغًا (issue)", "استرداد الأموال (refund)",
                     "إلغاء العملية (void)", "تحصيل المبلغ (capture)", "الاتجاه واللغة (dir/lang)"):
            self.assertIn(term, self.docs["ar"])

    def test_install_preserves_commands_with_arabic_context(self):
        en = build.gen_install_block(self.src)
        ar = build.gen_install_block(self.src, "ar")
        self.assertEqual(re.findall(r"`([^`]+)`", en), re.findall(r"`([^`]+)`", ar))
        self.assertIn("لكل أداة", ar)
        self.assertIn('<div dir="ltr">', ar)
        self.assertIn("</div>", ar)

    def test_generated_readmes_use_source_templates(self):
        expected = build.generated(self.src)
        for lang, name in (("en", "README.md"), ("ar", "README.ar.md")):
            self.assertEqual(expected[name].decode("utf-8"), self.docs[lang])