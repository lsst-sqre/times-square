.PHONY: help
help:
	@echo "Make targets"
	@echo "make init - Set up dev environment"
	@echo "make run - Start a local development instance"
	@echo "make update - Update pinned dependencies and hooks and run make init"
	@echo "make update-deps - Update pinned dependencies and hooks (releases at least 7 days old)"

.PHONY: init
init:
	uv sync --frozen --all-groups
	uv run prek install

.PHONY: run
run:
	uv run --only-group=nox nox -s run

.PHONY: update
update: update-deps init

# Packages that we publish ourselves. "make update-deps" takes a new release
# of these right away, without the seven-day wait.
#
# To exempt another package for a short time, add a
# "UV_COOLDOWN_EXEMPT += <name>" line below this list, together with a pin in
# pyproject.toml. The steps are in docs/dev/development.rst, under "When the
# wait blocks a release you need".
UV_COOLDOWN_EXEMPT = documenteer safir safir-arq safir-logging

# Tag patterns for pre-releases, such as v4.0.0-alpha.8, 10.0.0b4, 1.0rc1 and
# 1.0.dev1. "make update-deps" does not move a prek hook to a tag that
# matches one of these patterns.
PREK_EXCLUDE_TAGS = '*-{alpha,beta,rc}*' '*[0-9]{a,b,rc}[0-9]*' '*.dev[0-9]*'

# Updates every package in uv.lock and every prek hook to the newest release
# that is at least seven days old. This is the same wait as the Dependabot
# cooldown in .github/dependabot.yml.
#
# The first "uv lock" records the seven-day cutoff in uv.lock. With that
# record, "uv lock --check", "uv sync --locked" and "uv export --locked" fail
# unless they get the same cutoff. The second "uv lock" removes the record
# and keeps the versions.
#
# A package in uv.lock that is not in UV_COOLDOWN_EXEMPT, and whose locked
# release is less than seven days old, moves back to an older release. To
# take a newer release of one package, run "uv lock --upgrade-package <name>"
# after this target.
#
# "--freeze" keeps each prek hook pinned to a commit in
# .pre-commit-config.yaml. Without it, "prek autoupdate" replaces the commits
# with tags.
#
# The "--exclude-tag" options keep the hooks off pre-release tags. Without
# them, "prek autoupdate" takes a pre-release when it is the newest tag.
#
# scripts/update-uv-version.sh applies the same cutoff, so UV_VERSION in the
# workflows and the uv image in the Dockerfile get the uv release that
# uv.lock pins.
.PHONY: update-deps
update-deps:
	uv lock --upgrade --exclude-newer "7 days" \
	    $(foreach pkg,$(UV_COOLDOWN_EXEMPT),--exclude-newer-package $(pkg)=false)
	uv lock
	uv run --only-group=lint prek autoupdate --freeze --cooldown-days 7 \
	    $(foreach tag,$(PREK_EXCLUDE_TAGS),--exclude-tag $(tag))
	./scripts/update-uv-version.sh
