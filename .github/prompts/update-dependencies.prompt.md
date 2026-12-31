Update the project's pinned dependencies and hooks by running these steps. `make update` takes the newest releases that are at least seven days old; see "Updating dependencies" in `docs/dev/development.rst`.

1. Run `make update`.
2. Run `uv run --only-group=nox nox` to ensure linting, type checking, and tests pass.
3. If nox from previous step completed successfully, commit the changed files with a message: "Update dependencies".
