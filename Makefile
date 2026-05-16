# Makefile

.PHONY: test sync-schema sync-example check

test:
	.venv/bin/pytest

sync-schema:
	cp src/examen/artifact/schema.json skill/examen/artifact-schema.json

sync-example:
	cp tests/fixtures/example_quiz_small.json skill/examen/examples/example_quiz.json

check: sync-schema sync-example test
