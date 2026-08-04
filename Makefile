# Makefile

.PHONY: test typecheck lint sync-schema sync-example check dist publish dist-clean deploy smoke

test:
	.venv/bin/pytest

typecheck:
	.venv/bin/ty check

lint:
	.venv/bin/ruff check .

sync-schema:
	cp src/examen/artifact/schema.json skill/examen/artifact-schema.json

sync-example:
	cp tests/fixtures/example_quiz_small.json skill/examen/examples/example_quiz.json

check: sync-schema sync-example typecheck lint test

# --- Launch targets ---------------------------------------------------------

# Build wheel + sdist into dist/. Used by `publish`.
dist: dist-clean
	python3 -m venv .venv-build
	.venv-build/bin/pip install --upgrade pip build twine
	.venv-build/bin/python -m build
	.venv-build/bin/twine check dist/*
	./scripts/smoke-dist.sh

# Remove prior build artifacts.
dist-clean:
	rm -rf dist build src/examen.egg-info .venv-build

# Publish a fresh build to PyPI. Requires twine auth (token in keychain or
# ~/.pypirc) and a completely clean tree so untracked files cannot leak into
# the sdist.
publish:
	@test -z "$$(git status --porcelain --untracked-files=all)" || \
		(echo "ERROR: refusing to publish from a dirty or untracked tree"; exit 1)
	$(MAKE) dist
	.venv-build/bin/twine upload dist/*

# Deploy the hosted demo to Fly.io. Requires `fly auth login` to have been run.
deploy:
	fly deploy

# Run the automated smoke test against the hosted demo.
# Override URL: `make smoke URL=https://staging.example.com`
smoke:
	./scripts/smoke-hosted-demo.sh $(URL)
