.PHONY: help
help:
	@echo "Make targets"
	@echo "make init - Set up dev environment"
	@echo "make run - Start a local development instance"
	@echo "make update - Update pinned dependencies and hooks and run make init"
	@echo "make update-deps - Update pinned dependencies and hooks"

.PHONY: init
init:
	uv sync --frozen --all-groups
	uv run prek install

.PHONY: run
run:
	uv run --only-group=nox nox -s run

.PHONY: update
update: update-deps init

# Tag patterns for pre-releases, such as v4.0.0-alpha.8, 10.0.0b4, 1.0rc1 and
# 1.0.dev1. "make update-deps" does not move a prek hook to a tag that
# matches one of these patterns.
PREK_EXCLUDE_TAGS = '*-{alpha,beta,rc}*' '*[0-9]{a,b,rc}[0-9]*' '*.dev[0-9]*'

# Updates every package in uv.lock to its newest release, and every prek hook
# to its newest release that is at least seven days old. This is the same
# wait as the cooldown of the Dependabot "pre-commit" updates in
# .github/dependabot.yml. The wait covers the hooks only: "uv lock --upgrade"
# takes the newest release of each package, whatever its age.
#
# "--freeze" keeps each prek hook pinned to a commit in
# .pre-commit-config.yaml. Without it, "prek autoupdate" replaces the commits
# with tags.
#
# The "--exclude-tag" options keep the hooks off pre-release tags. Without
# them, "prek autoupdate" takes a pre-release when it is the newest tag.
.PHONY: update-deps
update-deps:
	uv lock --upgrade
	uv run --only-group=lint prek autoupdate --freeze --cooldown-days 7 \
	    $(foreach tag,$(PREK_EXCLUDE_TAGS),--exclude-tag $(tag))
	./scripts/update-uv-version.sh
