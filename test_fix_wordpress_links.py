import tempfile
import unittest
from pathlib import Path

from scripts import fix_wordpress_links as fixer


class FixWordPressLinksTests(unittest.TestCase):
    def test_builds_mapping_and_replaces_page_id_links(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            target_dir = root / "seeking-balance"
            target_dir.mkdir()
            (target_dir / "index.html").write_text(
                '<html><head>'
                '<link rel="canonical" href="https://washdish.github.io/seeking-balance/">'
                '<link rel="shortlink" href="https://washdish.github.io/?p=2089">'
                '</head><body><article id="post-2089" '
                'class="post-2089 page type-page status-publish hentry"></article></body></html>',
                encoding="utf-8",
            )
            source = root / "index.html"
            source.write_text(
                '<a href="https://washdish.github.io/?page_id=2089">Link</a>'
                '<a href="/?page_id=2089+">Malformed link</a>',
                encoding="utf-8",
            )

            link_map, host = fixer.build_link_map(root)
            updated, count = fixer.replace_wordpress_links(
                source.read_text(encoding="utf-8"), link_map, host
            )

            self.assertEqual(count, 2)
            self.assertIn(
                'href="https://washdish.github.io/seeking-balance/"', updated
            )
            self.assertNotIn("page_id", updated)

    def test_uses_article_post_id_when_shortlink_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            target_dir = root / "2016-seasonal-moments"
            target_dir.mkdir()
            (target_dir / "index.html").write_text(
                '<link rel="canonical" href="https://washdish.github.io/2016-seasonal-moments/">'
                '<article id="post-1519" '
                'class="post-1519 page type-page status-publish hentry"></article>',
                encoding="utf-8",
            )

            link_map, host = fixer.build_link_map(root)

            self.assertEqual(link_map[1519], "https://washdish.github.io/2016-seasonal-moments/")


if __name__ == "__main__":
    unittest.main()
