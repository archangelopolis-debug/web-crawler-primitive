import unittest
from crawl import (
    normalize_url,
    get_heading_from_html,
    get_first_paragraph_from_html,
    get_urls_from_html,
    get_images_from_html,
    extract_page_data,
)


class TestNormalizeURL(unittest.TestCase):
    def test_strip_scheme_https(self):
        self.assertEqual(normalize_url("https://www.boot.dev/blog/path"), "www.boot.dev/blog/path")

    def test_strip_scheme_http(self):
        self.assertEqual(normalize_url("http://www.boot.dev/blog/path"), "www.boot.dev/blog/path")

    def test_strip_trailing_slash(self):
        self.assertEqual(normalize_url("https://www.boot.dev/blog/path/"), "www.boot.dev/blog/path")

    def test_http_with_trailing_slash(self):
        self.assertEqual(normalize_url("http://www.boot.dev/blog/path/"), "www.boot.dev/blog/path")

    def test_all_four_forms_match(self):
        forms = [
            "https://www.boot.dev/blog/path/",
            "https://www.boot.dev/blog/path",
            "http://www.boot.dev/blog/path/",
            "http://www.boot.dev/blog/path",
        ]
        results = {normalize_url(f) for f in forms}
        self.assertEqual(len(results), 1)

    def test_root_no_slash(self):
        self.assertEqual(normalize_url("https://www.boot.dev"), "www.boot.dev")

    def test_root_with_slash(self):
        self.assertEqual(normalize_url("https://www.boot.dev/"), "www.boot.dev")


class TestGetHeadingFromHTML(unittest.TestCase):
    def test_h1_basic(self):
        html = "<html><body><h1>Test Title</h1></body></html>"
        self.assertEqual(get_heading_from_html(html), "Test Title")

    def test_h2_fallback(self):
        html = "<html><body><h2>Subheading</h2></body></html>"
        self.assertEqual(get_heading_from_html(html), "Subheading")

    def test_h1_priority_over_h2(self):
        html = "<html><body><h2>Second</h2><h1>First</h1></body></html>"
        self.assertEqual(get_heading_from_html(html), "First")

    def test_no_heading_returns_empty(self):
        html = "<html><body><p>No heading here.</p></body></html>"
        self.assertEqual(get_heading_from_html(html), "")


class TestGetFirstParagraphFromHTML(unittest.TestCase):
    def test_main_priority(self):
        html = """<html><body>
            <p>Outside paragraph.</p>
            <main>
                <p>Main paragraph.</p>
            </main>
        </body></html>"""
        self.assertEqual(get_first_paragraph_from_html(html), "Main paragraph.")

    def test_first_p_without_main(self):
        html = "<html><body><p>First.</p><p>Second.</p></body></html>"
        self.assertEqual(get_first_paragraph_from_html(html), "First.")

    def test_no_paragraph_returns_empty(self):
        html = "<html><body><h1>Only a heading.</h1></body></html>"
        self.assertEqual(get_first_paragraph_from_html(html), "")


class TestGetURLsFromHTML(unittest.TestCase):
    def test_get_urls_absolute(self):
        base = "https://crawler-test.com"
        html = '<html><body><a href="https://crawler-test.com"><span>Boot.dev</span></a></body></html>'
        self.assertEqual(get_urls_from_html(html, base), ["https://crawler-test.com"])

    def test_get_urls_relative(self):
        base = "https://crawler-test.com"
        html = '<html><body><a href="/about">About</a></body></html>'
        self.assertEqual(get_urls_from_html(html, base), ["https://crawler-test.com/about"])

    def test_get_urls_multiple(self):
        base = "https://crawler-test.com"
        html = '<html><body><a href="/one">1</a><a href="https://other.com/two">2</a></body></html>'
        self.assertEqual(
            get_urls_from_html(html, base),
            ["https://crawler-test.com/one", "https://other.com/two"],
        )

    def test_get_urls_none(self):
        base = "https://crawler-test.com"
        html = "<html><body><p>No links here.</p></body></html>"
        self.assertEqual(get_urls_from_html(html, base), [])


class TestGetImagesFromHTML(unittest.TestCase):
    def test_get_images_relative(self):
        base = "https://crawler-test.com"
        html = '<html><body><img src="/logo.png" alt="Logo"></body></html>'
        self.assertEqual(get_images_from_html(html, base), ["https://crawler-test.com/logo.png"])

    def test_get_images_absolute(self):
        base = "https://crawler-test.com"
        html = '<html><body><img src="https://cdn.example.com/pic.jpg"></body></html>'
        self.assertEqual(get_images_from_html(html, base), ["https://cdn.example.com/pic.jpg"])

    def test_get_images_missing_src(self):
        base = "https://crawler-test.com"
        html = '<html><body><img alt="no src"><img src="/ok.png"></body></html>'
        self.assertEqual(get_images_from_html(html, base), ["https://crawler-test.com/ok.png"])

    def test_get_images_none(self):
        base = "https://crawler-test.com"
        html = "<html><body><p>No images.</p></body></html>"
        self.assertEqual(get_images_from_html(html, base), [])


class TestExtractPageData(unittest.TestCase):
    def test_extract_page_data_basic(self):
        url = "https://crawler-test.com"
        html = """<html><body>
            <h1>Test Title</h1>
            <p>This is the first paragraph.</p>
            <a href="/link1">Link 1</a>
            <img src="/image1.jpg" alt="Image 1">
        </body></html>"""
        expected = {
            "url": "https://crawler-test.com",
            "heading": "Test Title",
            "first_paragraph": "This is the first paragraph.",
            "outgoing_links": ["https://crawler-test.com/link1"],
            "image_urls": ["https://crawler-test.com/image1.jpg"],
        }
        self.assertEqual(extract_page_data(html, url), expected)

    def test_extract_page_data_empty(self):
        url = "https://crawler-test.com"
        html = "<html><body></body></html>"
        expected = {
            "url": "https://crawler-test.com",
            "heading": "",
            "first_paragraph": "",
            "outgoing_links": [],
            "image_urls": [],
        }
        self.assertEqual(extract_page_data(html, url), expected)

    def test_extract_page_data_multiple(self):
        url = "https://crawler-test.com"
        html = """<html><body>
            <h1>Many</h1>
            <main><p>Lead paragraph.</p></main>
            <a href="/a">A</a>
            <a href="https://other.com/b">B</a>
            <img src="/x.png">
            <img src="https://cdn.com/y.png">
        </body></html>"""
        actual = extract_page_data(html, url)
        self.assertEqual(actual["heading"], "Many")
        self.assertEqual(actual["first_paragraph"], "Lead paragraph.")
        self.assertEqual(
            actual["outgoing_links"], ["https://crawler-test.com/a", "https://other.com/b"]
        )
        self.assertEqual(
            actual["image_urls"], ["https://crawler-test.com/x.png", "https://cdn.com/y.png"]
        )


if __name__ == "__main__":
    unittest.main()
