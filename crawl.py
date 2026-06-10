import asyncio
from typing import TypedDict
from urllib.parse import urljoin, urlparse

import aiohttp
from bs4 import BeautifulSoup, Tag


def normalize_url(url):
    parsed = urlparse(url)
    full_path = f"{parsed.netloc}{parsed.path}"
    if full_path.endswith("/"):
        full_path = full_path[:-1]
    return full_path


def get_heading_from_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    h_tag = soup.find("h1")
    if not isinstance(h_tag, Tag):
        h_tag = soup.find("h2")
    return h_tag.get_text(strip=True) if isinstance(h_tag, Tag) else ""


def get_first_paragraph_from_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    main_tag = soup.find("main")
    if isinstance(main_tag, Tag):
        p_tag = main_tag.find("p")
    else:
        p_tag = soup.find("p")
    return p_tag.get_text(strip=True) if isinstance(p_tag, Tag) else ""


def get_urls_from_html(html, base_url):
    soup = BeautifulSoup(html, "html.parser")
    urls = []
    for anchor in soup.find_all("a"):
        href = anchor.get("href")
        if href:
            urls.append(urljoin(base_url, href))
    return urls


def get_images_from_html(html, base_url):
    soup = BeautifulSoup(html, "html.parser")
    urls = []
    for img in soup.find_all("img"):
        src = img.get("src")
        if src:
            urls.append(urljoin(base_url, src))
    return urls


class PageData(TypedDict):
    url: str
    heading: str
    first_paragraph: str
    outgoing_links: list[str]
    image_urls: list[str]


def extract_page_data(html: str, page_url: str) -> PageData:
    return {
        "url": page_url,
        "heading": get_heading_from_html(html),
        "first_paragraph": get_first_paragraph_from_html(html),
        "outgoing_links": get_urls_from_html(html, page_url),
        "image_urls": get_images_from_html(html, page_url),
    }


class AsyncCrawler:
    def __init__(self, base_url, max_concurrency=5, max_pages=100):
        self.base_url = base_url
        self.base_domain = urlparse(base_url).netloc
        self.page_data = {}
        self.lock = asyncio.Lock()
        self.max_concurrency = max_concurrency
        self.max_pages = max_pages
        self.semaphore = asyncio.Semaphore(max_concurrency)
        self.session = None
        self.should_stop = False
        self.all_tasks = set()

    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.close()

    async def add_page_visit(self, normalized_url):
        async with self.lock:
            if self.should_stop:
                return False
            if len(self.page_data) >= self.max_pages:
                self.should_stop = True
                print("Reached maximum number of pages to crawl.")
                for task in self.all_tasks:
                    task.cancel()
                return False
            if normalized_url in self.page_data:
                return False
            self.page_data[normalized_url] = None
            return True

    async def get_html(self, url):
        headers = {"User-Agent": "BootCrawler/1.0"}
        async with self.session.get(url, headers=headers) as response:
            if response.status >= 400:
                raise Exception(f"HTTP error {response.status} fetching {url}")
            content_type = response.headers.get("content-type", "")
            if "text/html" not in content_type:
                raise Exception(f"expected text/html, got '{content_type}' from {url}")
            return await response.text()

    async def crawl_page(self, current_url=None):
        if current_url is None:
            current_url = self.base_url

        if self.should_stop:
            return

        if urlparse(current_url).netloc != self.base_domain:
            return

        normalized = normalize_url(current_url)

        async with self.semaphore:
            is_new = await self.add_page_visit(normalized)
            if not is_new:
                return

            print(f"crawling: {current_url}")
            try:
                html = await self.get_html(current_url)
            except Exception as e:
                print(f"  error fetching {current_url}: {e}")
                return

        page = extract_page_data(html, current_url)
        async with self.lock:
            self.page_data[normalized] = page

        urls = get_urls_from_html(html, self.base_url)
        tasks = []
        for url in urls:
            task = asyncio.create_task(self.crawl_page(url))
            self.all_tasks.add(task)
            task.add_done_callback(self.all_tasks.discard)
            tasks.append(task)
        await asyncio.gather(*tasks, return_exceptions=True)

    async def crawl(self):
        await self.crawl_page(self.base_url)
        return self.page_data


async def crawl_site_async(base_url, max_concurrency=5, max_pages=100):
    async with AsyncCrawler(base_url, max_concurrency, max_pages) as crawler:
        return await crawler.crawl()
