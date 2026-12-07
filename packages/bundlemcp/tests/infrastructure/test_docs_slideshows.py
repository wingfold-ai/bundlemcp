"""Slideshows embedded in the documentation are published in both colour schemes (DOC-25)."""

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[4]
DOCS = ROOT / "docs"
SPEC_MAP = ROOT / "apps/web/tests/spec-map.json"
THEMES = ("light", "dark")
# Folders of the docs tree that hold no page; snippets count, since pages include them. The
# publisher (apps/web/tests/slideshow/publish.mjs) scans the same tree.
NOT_PAGES = {"node_modules", ".vitepress", "public", "adr"}
EMBED = re.compile(r'<SlideShow\s+id="([a-z0-9-]+)"')


def embedded(docs: pathlib.Path) -> dict[str, list[str]]:
    """Each embedded slideshow's slug, with the pages that embed it."""
    found: dict[str, list[str]] = {}
    for path in sorted(docs.rglob("*.md")):
        relative = path.relative_to(docs)
        if NOT_PAGES.intersection(relative.parts[:-1]):
            continue
        for slug in EMBED.findall(path.read_text()):
            found.setdefault(slug, []).append(relative.as_posix())
    return found


def problems(docs: pathlib.Path, scenarios: list[dict]) -> list[str]:
    """Everything wrong with the slideshows a docs tree embeds and publishes."""
    found: list[str] = []
    published = docs / "public" / "slides"
    slugs = {scenario["slug"]: scenario["id"] for scenario in scenarios}
    pages = embedded(docs)
    for slug, embedding in sorted(pages.items()):
        for theme in THEMES:
            manifest_path = published / slug / theme / "manifest.json"
            if not manifest_path.is_file():
                found.append(
                    f"{', '.join(embedding)} embeds {slug!r}, not published in {theme}: "
                    "run the slideshow tests and npm run slides:publish in apps/web"
                )
                continue
            manifest = json.loads(manifest_path.read_text())
            if (manifest.get("version"), manifest.get("slug"), manifest.get("theme")) != (
                1,
                slug,
                theme,
            ):
                found.append(f"{manifest_path.relative_to(docs)}: wrong version, slug or theme")
            if slugs.get(slug) != manifest.get("id"):
                found.append(
                    f"{manifest_path.relative_to(docs)}: {manifest.get('id')!r} is not the "
                    f"scenario whose slug is {slug!r} in apps/web/tests/spec-map.json"
                )
            for entry in manifest.get("entries", []):
                if "file" in entry and not (manifest_path.parent / entry["file"]).is_file():
                    found.append(f"{manifest_path.relative_to(docs)} names missing {entry['file']}")
    if published.is_dir():
        for directory in sorted(published.iterdir()):
            if directory.name not in pages:
                found.append(f"public/slides/{directory.name} is published but no page embeds it")
    return found


def scenarios() -> list[dict]:
    return json.loads(SPEC_MAP.read_text())["scenarios"]


def write_manifest(docs: pathlib.Path, slug: str, theme: str, id_: str, files=("01.webp",)):
    folder = docs / "public" / "slides" / slug / theme
    folder.mkdir(parents=True, exist_ok=True)
    entries = [{"kind": "outcome", "file": file, "caption": "Done", "path": "/"} for file in files]
    manifest = {"version": 1, "slug": slug, "id": id_, "theme": theme, "entries": entries}
    (folder / "manifest.json").write_text(json.dumps(manifest))
    for file in files:
        (folder / file).write_bytes(b"RIFF")


def page(docs: pathlib.Path, slug: str) -> None:
    (docs / "manage").mkdir(parents=True, exist_ok=True)
    (docs / "manage" / "bundles.md").write_text(f'# Bundles\n\n<SlideShow id="{slug}" />\n')


SCENARIOS = [{"id": "E2E-47", "slug": "compose-a-bundle"}]


def test_doc25_the_published_docs_have_every_embedded_slideshow_in_both_schemes():
    """DOC-25: every slideshow the docs embed is published in light and dark, each manifest
    belongs to its scenario and names only files that exist, and nothing is published unembedded."""
    assert problems(DOCS, scenarios()) == []


def test_doc25_a_complete_tree_passes(tmp_path):
    """DOC-25: an embedded slideshow published in both schemes is accepted."""
    page(tmp_path, "compose-a-bundle")
    for theme in THEMES:
        write_manifest(tmp_path, "compose-a-bundle", theme, "E2E-47")
    assert problems(tmp_path, SCENARIOS) == []


def test_doc25_an_embed_without_its_dark_variant_fails(tmp_path):
    """DOC-25: a page that embeds a slideshow published only in light is named."""
    page(tmp_path, "compose-a-bundle")
    write_manifest(tmp_path, "compose-a-bundle", "light", "E2E-47")
    [problem] = problems(tmp_path, SCENARIOS)
    assert "manage/bundles.md" in problem and "dark" in problem


def test_doc25_a_manifest_naming_a_missing_file_fails(tmp_path):
    """DOC-25: a manifest that names a screenshot which is not there is named."""
    page(tmp_path, "compose-a-bundle")
    for theme in THEMES:
        write_manifest(tmp_path, "compose-a-bundle", theme, "E2E-47")
    (tmp_path / "public/slides/compose-a-bundle/dark/01.webp").unlink()
    [problem] = problems(tmp_path, SCENARIOS)
    assert "missing 01.webp" in problem


def test_doc25_a_manifest_of_another_scenario_fails(tmp_path):
    """DOC-25: a manifest whose id is not the scenario with that slug is named."""
    page(tmp_path, "compose-a-bundle")
    for theme in THEMES:
        write_manifest(tmp_path, "compose-a-bundle", theme, "E2E-99")
    assert len(problems(tmp_path, SCENARIOS)) == 2


def test_doc25_a_slideshow_no_page_embeds_fails(tmp_path):
    """DOC-25: a published slideshow that no page embeds any more is named."""
    for theme in THEMES:
        write_manifest(tmp_path, "compose-a-bundle", theme, "E2E-47")
    [problem] = problems(tmp_path, SCENARIOS)
    assert "no page embeds it" in problem
