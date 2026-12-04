# The MCP python-sdk's "simple-auth" example, unmodified, run as one container:
# an OAuth 2.1 authorization server with a demo login form and an MCP resource
# server that accepts only its tokens. serve.py binds both to every interface
# and pre-registers the gateway as a client; see README.md.
FROM python:3.15.2-slim-bookworm@sha256:498829c717b1e59fc42f0e7865eafe4e04ca0f70a3769d4ae70ba218df54507c
WORKDIR /app
# the SDK release v2.2.0, by commit so the build cannot move with the tag
ARG SDK_COMMIT=9972c21aa42054fb1450c5fc614761ed11847ec6
ARG SDK_GIT=git+https://github.com/modelcontextprotocol/python-sdk.git@${SDK_COMMIT}
# everything the example needs is hash-pinned in requirements.txt; the three SDK packages
# come from git at that commit, which pip cannot hash-check, so they install without
# their dependencies
COPY requirements.txt .
# git is needed only to fetch the SDK and is purged in the same layer; a pinned Debian
# package version breaks the build as soon as the security archive drops that version
# (DL3008). The git requirements are pinned by commit, which DL3013 does not recognize.
# hadolint ignore=DL3008,DL3013
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && pip install --no-cache-dir --require-hashes -r requirements.txt \
    && pip install --no-cache-dir --no-deps \
        "mcp @ ${SDK_GIT}" \
        "mcp-types @ ${SDK_GIT}#subdirectory=src/mcp-types" \
        "mcp-simple-auth @ ${SDK_GIT}#subdirectory=examples/servers/simple-auth" \
    && apt-get purge -y git && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*
COPY serve.py .
EXPOSE 9000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=6 \
    CMD ["python", "-c", "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:9000/.well-known/oauth-protected-resource/mcp', timeout=3).status == 200 else 1)"]
CMD ["python", "serve.py"]
