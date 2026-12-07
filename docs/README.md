# docs/

Two audiences share this folder.

## The documentation site (users and operators)

The Markdown pages in `guide/`, `self-hosting/`, `manage/`, `connect/` and `integrate/` plus `index.md` are a
[VitePress](https://vitepress.dev) site (the documentation spec). Run it locally:

```bash
# from the repository root
npm run docs:install
npm run docs:dev    # http://localhost:5173
npm run docs:build  # static output in docs/.vitepress/dist

# or inside docs/, as CI runs it
cd docs && npm ci && npm run dev
```

Navigation lives in `.vitepress/config.ts`; add a page there when you add a file. Pages describe shipped behaviour only,
and change in the same PR as the behaviour they describe (DOC-5).

### Publishing

`.github/workflows/publish-docs.yml` builds the site on every push to `main` that touches `docs/` (or when run by hand
from the **Actions** tab) and deploys it to GitHub Pages, which serves it at `https://bundlemcp.dev` (DOC-6). Pages
redirects HTTP to HTTPS and `www.bundlemcp.dev` to `bundlemcp.dev`, serves `/guide/quickstart` from
`guide/quickstart.html`, and answers unknown paths with `404.html`. CI fails any build over 100 MB, a guard against an
accidental large file far below Pages' 1 GB.

One-time setup:

1. **GitHub → Settings → Pages**: set **Source** to **GitHub Actions**, run the workflow once, then enter
   `bundlemcp.dev` as the **Custom domain** and, once the certificate is issued, tick **Enforce HTTPS**.
2. **DNS** (at Infomaniak): `bundlemcp.dev` has GitHub's `A` records (`185.199.108.153` to `185.199.111.153`) and
   `AAAA` records (`2606:50c0:8000::153` to `2606:50c0:8003::153`); `www.bundlemcp.dev` is a `CNAME` to
   `wingfold-ai.github.io`.
3. **GitHub → Settings → Secrets and variables → Actions**, repository level:

   | Kind | Name | Value |
   |---|---|---|
   | Variable | `DOCS_PLAUSIBLE_SCRIPT_URL` | optional: Plausible script URL; unset, no analytics are loaded |
   | Variable | `DOCS_REPOSITORY_PUBLIC` | `true` once the source repository is public; otherwise no repository links |

   Until `DOCS_REPOSITORY_PUBLIC` is `true`, the build leaves out every link into the repository: the GitHub icon,
   "Edit this page", the home page's GitHub button, and links in pages and in requirement texts, which keep their
   text. The quickstart, the home page and the deployment page show a `<RepositoryNotice />` instead.
   `tools/check_docs_repository_links.py` checks both builds in CI. Set the variable and publish again to show them.

   `bundlemcp.com` and `www.bundlemcp.com` stay on the Infomaniak web hosting, where the site was served before. The
   `.htaccess` left there redirects every host name other than `bundlemcp.dev`, with the path, to
   `https://bundlemcp.dev` (301). Leave those files in place while the domain should keep redirecting.

   The build also writes `sitemap.xml`, listing every page under `https://bundlemcp.dev`, and `public/robots.txt`
   points crawlers to it; `tools/check_docs_sitemap.py` checks both in CI. Each page's date, on the page and in the
   sitemap, is the last commit that changed it, which is why the publish workflow checks out the full history.
The build also writes `llms.txt`, every sidebar page with its title, URL and description for AI assistants, and
`llms-full.txt`, the Markdown of the same pages. Each page's `description` frontmatter is its search-result snippet,
`og:description` and `llms.txt` line, so a new page needs one, at most 160 characters.

### Writing a blog post

A post is one file, `blog/<slug>.md`, published at `/blog/<slug>`. It starts with this frontmatter and has no `#`
heading of its own; the post header shows the title, the date and the author line:

```yaml
---
title: The title of the post
description: One or two sentences for the blog index, the feed, search results and link previews.
summary: >-
  Two sentences under the title, like the standfirst of a news article: the key fact and what the post
  covers.
date: 2026-12-01
author: Marius Högger
draft: true
---
```

`summary` is shown between the title and the date line. It states the post's key facts, so a reader who stops there
still knows the point; `description` stays the short teaser for listings and previews. `author` must be a name in the
`AUTHORS` table of `.vitepress/blog-posts.ts`, which holds the profile the author line links to. A post with a field
missing, a date not written `YYYY-MM-DD` or an unknown author fails the build.

`draft: true`, written exactly so, keeps a post out of the production build: no page, no entry in the blog index, the
RSS feed (`/blog/feed.xml`), the sitemap or `llms.txt`. `npm run dev` still shows it, marked as a draft. Delete the
line to publish. A draft is public in the repository, so a post goes in as a draft only once it is close to done.

A post is a normal blog post for developers who work with MCP, not an article about bundlemcp. Each topic is introduced
on a neutral level first: the problem, why it is hard and which approaches are valid. Only after that may a section of
its own show how bundlemcp solves it, and that section names bundlemcp as one worked example. A post never opens with
bundlemcp and never explains a general concept, such as what a gateway is, through bundlemcp. Posts do not refer to
their author ("I", "my gateway") and do not name the libraries or services behind bundlemcp (write "a shared store", not
the product), unless the post is about that choice. Diagrams use the palette of `likec4/model.c4`: teal for bundlemcp,
slate for everything else. Every diagram in a post carries a caption that says in a sentence what it shows and how to
read its numbered steps: `<LikeC4Diagram view="…" caption="…" />`.

An inline tag such as `<Badge … />` must never start a source line. Markdown then reads it
as an HTML block and breaks the paragraph in two. `rumdl fmt` rewraps without knowing this, so check
`grep -n '^<Badge' blog/*.md` after formatting a post. Nor may a source line break fall directly between two
inline elements, such as a version tag and a link: the page build drops that line break, and the two words run together.
Every MCP version date in running text links to that version's spec page, for example
`[2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25)`. A date that is a literal protocol value stays
in backticks, and dates in code stay as they are. Every mention of an SEP links to that proposal.

Before a post goes in, check that it reads cold: the `progressive-read` workflow
(`.claude/workflows/progressive-read.js`, run from Claude Code with the post's Markdown as `args.text`) gives every
paragraph to a fresh agent that has read only the paragraphs before it, and reports where such a reader loses the
thread. Fix the first failing paragraph, then run it again, since a changed paragraph changes what every later reader
sees.

Published posts are listed newest first on `/blog/`, in the feed and under `## Blog` in `llms.txt`;
`tools/check_docs_blog.py` checks in CI that the three agree and that no draft was built.

## Brand assets

`public/` holds the logo files the site and the repository README use. The bundle mark (`logo-mark.svg`, `logo.svg`) is
hand-drawn; the wordmark files (`wordmark-*.svg`, `lockup-*.svg`, `banner.svg`) are generated from
`brand/logo-text.html`, the wordmark's HTML source, by tracing the Roboto outlines so they render without a web font:

```bash
uv run --with fonttools python docs/brand/build_logo_text.py
```

Edit the HTML, re-run the script, commit both.

`public/og-image.png` is the link-preview image (1200×630) that every page's Open Graph and Twitter card tags point to,
so a shared link shows the logo, the headline and the servers-to-bundle diagram. It is rendered from
`.vitepress/og-image/og.html`, which uses the logo files above:

```bash
uv run --no-project --with playwright tools/render_og_image.py
```

Commit the HTML and the PNG together. LinkedIn caches a preview for days; after a change, refresh it once with
LinkedIn's Post Inspector.

## Diagrams

The context and deployment diagrams in the guides are live views of the LikeC4 model in `likec4/`. `npm run build` and
`npm run dev` first run `likec4 codegen webcomponent`, which compiles every view into `public/likec4-views.js` (ignored
by git); the `LikeC4Diagram` component in `.vitepress/theme/` loads that bundle on demand and renders `<likec4-view>`,
with pan, zoom, click-through navigation and a fullscreen browser. Edit the model, and the next build picks it up.

## Architecture material (contributors)

| | |
|---|---|
| [arc42/](arc42/README.md) | Architecture rationale, arc42 sections |
| [adr/](adr/README.md) | Architecture decision records, append-only |
| [likec4/](likec4/) | Diagrams as a LikeC4 model (`npx likec4 validate docs/likec4`) |

These are excluded from the site (`srcExclude` in the config): they link into `openspec/` and are read on GitHub.
