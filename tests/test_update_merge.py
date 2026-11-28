"""Tests for the ``update`` merge pipeline and download retries."""

import lzma
import struct

import pytest

from warframe_profile.scripts import update_export_db as update


def _export() -> dict:
    return {
        "dict": {
            "/Lotus/Language/Weapons/LatoPrime": "Lato Prime",
            "/Lotus/Language/Weapons/LatoPrimeBarrel": "Lato Prime Barrel",
        },
        "weapons": {
            "/Lotus/Weapons/Tenno/LatoPrime": {
                "name": "/Lotus/Language/Weapons/LatoPrime",
                "masteryReq": 4,
                "productCategory": "Pistols",
            },
            "/Lotus/Weapons/Tenno/LatoPrimeBarrel": {
                "name": "/Lotus/Language/Weapons/LatoPrimeBarrel",
                "tradable": True,
                "primeSellingPrice": 15,
            },
        },
        "recipes": {
            "/Lotus/Recipes/LatoPrimeBlueprint": {"resultType": "/Lotus/Weapons/Tenno/LatoPrime"}
        },
    }


def _wfcd() -> list[dict]:
    return [
        {
            "uniqueName": "/Lotus/Weapons/Tenno/LatoPrime",
            "name": "Lato Prime",
            "isPrime": True,
            "category": "Secondary",
            "components": [
                {
                    "uniqueName": "/Lotus/Weapons/Tenno/LatoPrimeBarrel",
                    "itemCount": 1,
                    "ducats": 15,
                    "dropData": {"secret": True},
                }
            ],
        }
    ]


def test_merge_resolves_names_and_enriches_components():
    merged = update.merge(_export(), _wfcd())

    lato = next(
        item for item in merged["items"] if item["uniqueName"] == "/Lotus/Weapons/Tenno/LatoPrime"
    )
    assert lato["name"] == "Lato Prime"
    assert lato["isPrime"] is True
    assert lato["category"] == "Secondary"
    assert lato["masteryReq"] == 4

    component = lato["components"][0]
    assert component["name"] == "Lato Prime Barrel"
    assert component["tradable"] is True
    assert component["primeSellingPrice"] == 15
    assert "dropData" not in component  # bulky data is stripped


def test_merge_keeps_recipes_and_locale():
    export = _export()
    merged = update.merge(export, _wfcd())

    assert merged["recipes"] == export["recipes"]
    assert merged["dict"] == export["dict"]


def test_merge_includes_wfcd_only_prime_items():
    merged = update.merge(
        {"dict": {}, "weapons": {}},
        [
            {
                "uniqueName": "/Lotus/Weapons/Tenno/NewPrime",
                "name": "New Prime",
                "isPrime": True,
            }
        ],
    )

    assert any(item["name"] == "New Prime" for item in merged["items"])


def test_download_de_index_parses_compressed_index(monkeypatch):
    payload = lzma.compress(
        b"ExportWeapons_en.json!00_weapons\nExportRecipes_en.json!00_recipes\n\n"
    )
    monkeypatch.setattr(update, "download_bytes", lambda _url: payload)

    index = update.download_de_index("en")

    assert index == {
        "ExportWeapons_en.json": "ExportWeapons_en.json!00_weapons",
        "ExportRecipes_en.json": "ExportRecipes_en.json!00_recipes",
    }


def test_download_de_index_ignores_declared_size(monkeypatch):
    """DE's index declares its size *and* ends with an end-of-stream marker.

    Some liblzma builds (CPython on Windows) reject that redundancy, so the
    header size must be ignored in favour of the end-of-stream marker.
    """
    data = b"ExportWeapons_en.json!00_weapons\n"
    payload = bytearray(lzma.compress(data, format=lzma.FORMAT_ALONE))
    # Mark a deliberately wrong uncompressed size so decoding fails unless the
    # header size is replaced with "unknown".
    payload[5:13] = struct.pack("<Q", len(data) + 1)
    monkeypatch.setattr(update, "download_bytes", lambda _url: bytes(payload))

    index = update.download_de_index("en")

    assert index == {"ExportWeapons_en.json": "ExportWeapons_en.json!00_weapons"}


def test_normalize_de_manifest_converts_official_list():
    normalized = update.normalize_de_manifest(
        "ExportWeapons",
        {
            "ExportWeapons": [
                {"uniqueName": "/Lotus/Weapons/A", "name": "A"},
                {"uniqueName": "/Lotus/Weapons/B", "name": "B"},
            ]
        },
    )

    assert normalized == {
        "/Lotus/Weapons/A": {"uniqueName": "/Lotus/Weapons/A", "name": "A"},
        "/Lotus/Weapons/B": {"uniqueName": "/Lotus/Weapons/B", "name": "B"},
    }


def test_download_de_export_uses_official_manifests(monkeypatch):
    index = {f"{stem}_en.json": f"{stem}_en.json!00_hash" for stem in update.DE_FILES}
    monkeypatch.setattr(update, "download_de_index", lambda _language: index)

    requested: list[str] = []

    def fake_json(url: str):
        requested.append(url)
        stem = url.rsplit("/", 1)[-1].split("_en.json", 1)[0]
        return {stem: [{"uniqueName": f"/{stem}", "name": stem}]}

    monkeypatch.setattr(update, "download_json_with_retry", fake_json)

    combined = update.download_de_export("en")

    assert set(combined) == set(update.DE_FILES.values())
    assert combined["weapons"] == {
        "/ExportWeapons": {"uniqueName": "/ExportWeapons", "name": "ExportWeapons"}
    }
    assert len(requested) == len(update.DE_FILES)
    assert all(url.startswith(update.DE_CONTENT_BASE) for url in requested)


def test_download_json_with_retry_recovers(monkeypatch):
    attempts: list[str] = []

    def fake_download(url: str):
        attempts.append(url)
        if len(attempts) < 3:
            raise OSError("temporary failure")
        return {"ok": True}

    monkeypatch.setattr(update, "download_json", fake_download)
    monkeypatch.setattr(update.time, "sleep", lambda _seconds: None)

    assert update.download_json_with_retry("https://example.test/x") == {"ok": True}
    assert len(attempts) == 3


def test_download_json_with_retry_raises_after_attempts(monkeypatch):
    def always_fail(_url: str):
        raise OSError("nope")

    monkeypatch.setattr(update, "download_json", always_fail)
    monkeypatch.setattr(update.time, "sleep", lambda _seconds: None)

    with pytest.raises(OSError):
        update.download_json_with_retry("https://example.test/x", attempts=2)
