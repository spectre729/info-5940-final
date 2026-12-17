"""Read the published jobs of configured Greenhouse employers."""

import json
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlsplit

from app.contracts.types import AppError, ErrorCode
from app.discovery.ashby import MAX_BOARD_ROWS, SLUG, fetch_board
from app.discovery.sources import MAX_RESULTS, Posting, SearchPage
from app.model_gateway.validation import bounded, require

HOSTS = {
    "boards.greenhouse.io": "job-boards.greenhouse.io",
    "job-boards.greenhouse.io": "job-boards.greenhouse.io",
    "job-boards.eu.greenhouse.io": "job-boards.eu.greenhouse.io",
}


class Description(HTMLParser):
    def __init__(self, content):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = None
        self.feed(unescape(content))
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden = tag
        if tag == "br" and not self.hidden:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag == self.hidden:
            self.hidden = None
        if tag in ("li", "p", "div", "h2", "h3") and not self.hidden:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


@dataclass(frozen=True, slots=True)
class GreenhouseBoard:
    slug: str
    company: str

    def __post_init__(self):
        require(bool(SLUG.fullmatch(self.slug)) and self.slug.casefold() != "internal")
        bounded(self.company, 300)

    @property
    def endpoint(self):
        return f"https://boards-api.greenhouse.io/v1/boards/{self.slug}/jobs?content=true"

    async def search_page(self, transport, options):
        return await fetch_board(self, transport, options)

    def decode(self, body, options, now):
        try:
            rows = json.loads(body)["jobs"]
            require(isinstance(rows, list) and len(rows) <= MAX_BOARD_ROWS)
        except (TypeError, ValueError, KeyError, RecursionError):
            raise AppError(ErrorCode.VALIDATION) from None
        results = {}
        rejected = 0
        for row in rows:
            try:
                title = row["title"]
                location = row["location"]["name"]
                if not all(word in title.casefold() for word in options.keywords.casefold().split()):
                    continue
                if options.location.casefold() not in location.casefold():
                    continue
                identifier = row["id"]
                require(type(identifier) is int and identifier > 0)
                url = urlsplit(row["absolute_url"])
                require(url.scheme == "https" and url.netloc in HOSTS
                        and url.path.strip("/").casefold() == f"{self.slug.casefold()}/jobs/{identifier}")
                text = " ".join("".join(Description(row["content"]).parts).split())
                results.setdefault(identifier, Posting(
                    source="greenhouse", source_id=f"{self.slug.casefold()}/{identifier}",
                    title=title, employer=self.company, location=location, text=text[:60_000],
                    url=f"https://{HOSTS[url.netloc]}/{self.slug}/jobs/{identifier}",
                    posted=row.get("first_published"), fetched_at=now,
                ))
            except (AppError, AttributeError, KeyError, TypeError, ValueError):
                rejected += 1
        return SearchPage(tuple(results.values())[:MAX_RESULTS], rejected)
