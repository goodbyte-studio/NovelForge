"""The GitHub manual is also the generated website guide."""
import unittest

from tools import build_site
from tools.guide_markdown import inline, render_guide
from tests.test_site import parse

class UserGuide(unittest.TestCase):
    def test_guide_is_in_navigation_and_has_a_table_of_contents(self):
        guide = build_site.OUT / "guide" / "index.html"
        page = parse(guide)
        self.assertEqual(page.canonical, build_site.SITE + "guide/")
        for slug in ("quick-start", "install-and-launch", "write-and-organise-scenes",
                     "create-an-illustrated-fantasy-map", "back-up-and-recover-work",
                     "preferences-and-updates", "troubleshooting"):
            self.assertIn(slug, page.ids)
            self.assertIn("#" + slug, page.anchors)
        self.assertIn("guide/", parse(build_site.OUT / "index.html").anchors)
        self.assertGreaterEqual(len([img for img in page.images if "/guide/" in img["src"]]), 10)

    def test_markup_escaped_and_link_scheme_checked(self):
        self.assertIn("&lt;script&gt;", inline("<script>"))
        self.assertIn("<strong>Safe</strong>", inline("**Safe**"))
        with self.assertRaises(ValueError):
            inline("[unsafe](javascript:alert)")
        with self.assertRaises(ValueError):
            render_guide("# Title\n\nLead\n\n## Duplicate\n\n## Duplicate")

    def test_manual_links_are_in_readme_and_machine_readable_site(self):
        readme = (build_site.ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("(docs/USER_GUIDE.md)", readme)
        self.assertIn(build_site.SITE + "guide/", readme)
        self.assertIn("NovelForge user guide", build_site.llms_full())
