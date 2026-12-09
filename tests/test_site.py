"""Phase 7: the static demo page (acceptance tests S1 to S4). No network, no API."""

import json
import re
from html.parser import HTMLParser

from feedmapper.publish import SUMMARY
from feedmapper.report import enrich, pct
from feedmapper.site import FEATURED, SITE, build


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags: list[tuple[str, dict]] = []
        self.text: list[str] = []
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        self.in_style = tag in {"style", "title"}

    def handle_endtag(self, tag):
        self.in_style = False

    def handle_data(self, data):
        if not self.in_style:
            self.text.append(data)


def parsed(html: str) -> Page:
    p = Page()
    p.feed(html)
    return p


def test_s1_committed_page_is_a_fresh_build():
    assert SITE.read_text(encoding="utf-8") == build(), "docs/index.html is stale: run `feedmapper site`"


def test_s1_headline_figures_come_from_the_results_files():
    html = build()
    p = json.loads(SUMMARY.read_text(encoding="utf-8"))
    pub, cov = p["published"], p["coverage"]
    for figure in (
        f"{pub['k']} of {pub['n']} published values right ({pct(pub['rate'])}",
        f"lower 95% bound {pct(pub['wilson95'][0])}",
        f"{cov['k']} of {cov['n']} wanted values published ({pct(cov['rate'])})",
        f"{p['queue']['rows']} values across all 40 products",
    ):
        assert figure in html, figure
    calls = sum(x["run"]["model_calls"] for x in enrich("run", "K")["repeats"])
    assert f"{calls} recorded model calls" in html


def test_s1_every_percentage_on_the_page_is_in_a_results_file_or_a_target():
    text = " ".join(parsed(build()).text)
    found = set(re.findall(r"\d+(?:\.\d+)?%", text))
    targets = {"95%", "80%", "1%", "2%"}
    known = set()
    for path in (SUMMARY,):
        for v in re.findall(r'"rate": ([\d.]+)', path.read_text(encoding="utf-8")):
            known.add(pct(float(v)))
    for v in re.findall(r"[\d.]+", json.dumps(enrich("run", "K"))):
        try:
            known.add(pct(float(v)))
        except ValueError:
            pass
    assert found - targets <= known, found - targets - known


def test_s2_nothing_is_loaded_from_the_network_and_there_is_no_script():
    p = parsed(build())
    for tag, attrs in p.tags:
        assert tag not in {"script", "iframe", "img", "link"}, tag
        assert "src" not in attrs
    assert "@import" not in build() and "url(" not in build()


def test_s3_phone_viewport_and_text_labels_for_every_outcome():
    html = build()
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in html
    assert ".scroll{overflow-x:auto" in html
    for cls, word in (("ok", "Published"), ("warn", "To review"), ("ok", "Right")):
        assert re.search(rf'class="tag {cls}">[^<]*{word}', html), word
    assert all(re.search(r'class="tag \w+">\S+ \w', m) for m in re.findall(r'class="tag \w+">[^<]*', html))


def test_s4_sample_data_notice_comes_first():
    html = build()
    assert "<title>AI Product Feed Mapper: demo (sample data)</title>" in html
    assert "".join(parsed(html).text).strip().startswith("Sample data: every product")
    assert '<main><p class="notice"' in html


def test_walkthrough_shows_the_featured_product_end_to_end():
    html = build()
    rec = next(json.loads(x) for x in open("data/enrich/records.jsonl", encoding="utf-8") if FEATURED in x)
    assert rec["given"]["name"] in html
    for part in ("1. What the supplier sent", "2. What the agent did", "3. Each value", "4. The product in each"):
        assert part in html
    for f in ("shopify-products.csv", "woocommerce-products.csv", "google-merchant-products.tsv"):
        assert f"<code>{f}</code></h4>" in html
