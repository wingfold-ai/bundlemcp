# Tasks

## 1. Deploy to GitHub Pages (DOC-6)

- [x] 1.1 Rewrite `publish-docs.yml`: build, check repository links, check the 100 MB guard, upload the Pages artifact
  and deploy it from a job in the `github-pages` environment. Drop the FTP upload and the password step.
- [x] 1.2 Set the CI `docs` job's size check to 100 MB.
- [x] 1.3 Remove `docs/public/.htaccess` and `docs/.vitepress/basic-auth.htaccess`, and describe the hosting, the
  one-time setup and the `bundlemcp.com` redirect in `docs/README.md`.

## 2. Switch over

- [ ] 2.1 Enable Pages with GitHub Actions as its source, deploy, and set `bundlemcp.dev` as the custom domain.
- [ ] 2.2 Point the `bundlemcp.dev` DNS records at GitHub Pages; once the certificate is issued, enforce HTTPS. Verify
  `https://bundlemcp.dev`, the `www` redirect and `https://bundlemcp.com/guide/quickstart`.

## 3. Verification

- [x] 3.1 Run the gates: `uv run rumdl check .`, the `tools/check_*.py` scripts and `openspec validate --all --strict`.
