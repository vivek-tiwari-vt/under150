"""web/ files go out gzipped with cache headers; API, TwiML and socket responses are never compressed or cached."""

import httpx
import pytest

from under150.api import app as appmod

GZ = {"Accept-Encoding": "gzip"}


def _client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test")


@pytest.mark.parametrize(
    "path,cache",
    [
        ("/", "no-cache"),
        ("/practice.html", "no-cache"),
        ("/styles.css", "public, max-age=3600"),
        ("/practice.js", "public, max-age=3600"),
    ],
)
async def test_text_files_are_gzipped_with_cache_headers(path, cache):
    async with _client() as c:
        r = await c.get(path, headers=GZ)
    assert r.status_code == 200 and r.headers["content-encoding"] == "gzip"
    assert r.headers["cache-control"] == cache
    assert "accept-encoding" in r.headers["vary"].lower()


async def test_images_are_cached_longer_and_not_recompressed():
    async with _client() as c:
        r = await c.get("/og.jpg", headers=GZ)
    assert r.status_code == 200 and "content-encoding" not in r.headers
    assert r.headers["cache-control"] == "public, max-age=86400"


async def test_api_and_twiml_are_never_compressed_or_cached():
    async with _client() as c:
        api = await c.get("/api/scenarios", headers=GZ)
        twiml = await c.post("/twiml/voice", headers=GZ, data={"CallSid": "CA1"})
    assert api.status_code == 200 and len(api.content) > 500  # big enough that gzip would apply
    for r in (api, twiml):
        assert "content-encoding" not in r.headers
        assert "public" not in r.headers.get("cache-control", "")


async def test_a_page_revalidates_with_a_304():
    async with _client() as c:
        first = await c.get("/practice.html", headers=GZ)
        again = await c.get("/practice.html", headers={**GZ, "If-None-Match": first.headers["etag"]})
    assert again.status_code == 304 and not again.content


async def test_trainer_page_is_gzipped_and_revalidates():
    async with _client() as c:
        r = await c.get("/trainer", headers=GZ)
        again = await c.get("/trainer", headers={**GZ, "If-None-Match": r.headers.get("etag", "-")})
    assert r.status_code == 200 and r.headers["content-encoding"] == "gzip"
    assert r.headers["cache-control"] == "no-cache" and "Trainer" in r.text
    assert again.status_code == 304
