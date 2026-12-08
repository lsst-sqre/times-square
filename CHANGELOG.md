# Change log

<!--
Generate new changelog fragments with: scriv create.

Collect fragments into this file with: scriv collect --version X.Y.Z
-->

<!-- scriv-insert-here -->

<a id='changelog-0.27.6'></a>
## 0.27.6 (2026-12-08)

### Other changes

- Times Square now uses [HTTPX2](https://pydantic.dev/docs/httpx2/get-started/) instead of HTTPX for its requests to GitHub and Noteburst, following Safir 16.0.0, which switched all of its interfaces to HTTPX2 because HTTPX is no longer publicly maintained. Safir 16.0.0 or later is now required. The API of the HTTP client is unchanged, but there are a few differences that operators may notice: HTTPX2 verifies TLS certificates against the operating system's trust store rather than the certifi bundle, its loggers are named `httpx2` and `httpcore2` rather than `httpx` and `httpcore`, and its default `User-Agent` is `python-httpx2`.

- Update dependencies. Notably, Safir is updated from 15.2 to 16.0, FastAPI to 0.165, and Uvicorn to 0.56. Safir 16's database support adds the Cloud SQL Python Connector and its Google Cloud dependencies to the image, although Times Square does not use them.

<a id='changelog-0.27.5'></a>
## 0.27.5 (2026-11-27)

### Bug fixes

- Times Square now accepts `check_suite` webhooks for check suites that have no head branch. GitHub can report a check suite's head branch as null, and Times Square failed to parse such a webhook, so the delivery failed and no check runs were created. The commit is still checked only if it is on a branch of the repository: the head of a branch, or in the history of the default branch.

### Other changes

- Times Square now explicitly refuses to check notebooks from forks. Before creating or re-running GitHub check runs, the worker verifies that the repository's owner is in `TS_GITHUB_ORGS` and that the head commit is on a branch of the repository: either the head of a branch, or in the history of the branch it was pushed to or of the default branch. A fork's commits are on none of the repository's branches, while commits that arrived through a merged pull request from a fork, and commits in an installed repository that is itself a fork, are still checked. Previously, forks were excluded only as a side effect of GitHub sending `check_suite` webhook events solely for commits pushed to the repository where the app is installed.

  Commits that were pushed to the repository but are no longer on any of these branches are skipped too, since GitHub serves them just like a fork's commits. Examples are the head commit of a pull request whose branch was deleted after a squash or rebase merge, and a commit that was force-pushed away. Re-running a check on such a commit, or on a fork's commit, concludes it as cancelled, with a summary that names both possible causes. The conclusion is not neutral because GitHub counts a neutral check as passing for required status checks, so a refused re-run would otherwise turn an earlier failure into a pass.

  A check suite is requested seconds after a push, and for a moment GitHub may still show the branch as it was before the push, which looks like a commit that is not on the branch. So when a newly requested check suite's commit is not found, but its head branch is not found either or is at an ancestor of the commit, the worker defers the job and tries again up to three times over about 30 seconds before skipping it. A deferral does not post a Slack alert, and each deferral and the final outcome are logged with the attempt number. The commit is checked only if a later attempt finds it on a branch, so for a fork's commit this only delays the skip. Check suites with no head branch, rerequested check suites, and re-requested check runs are not retried, since GitHub lagging behind a push does not explain why their commits are missing.

- Times Square now ignores `pull_request` webhook events instead of queuing a worker task that did nothing, so a GitHub error can no longer post a Slack worker alert for such an event. The GitHub App no longer needs to subscribe to the **Pull request** event, and the app-creation template URLs in the documentation no longer request it. An existing Times Square GitHub App can be unsubscribed from the event in its **Permissions & events** settings; Times Square ignores the event if it is still delivered. Keep the **Pull requests** read-only permission, which Times Square uses to show pull request details on its pull request preview pages.

<a id='changelog-0.27.4'></a>
## 0.27.4 (2026-11-19)

### Other changes

- Update dependencies. Notably, SQLAlchemy is updated from 2.0 to 2.1, FastAPI to 0.162, python-dateutil to 4.0, and gidgethub to 6.0. SQLAlchemy 2.1 removes its deprecated mypy plugin, so the plugin and the `sqlalchemy[mypy]` extra are dropped from the type-checking configuration, and the page store now explicitly narrows the nullable columns that SQLAlchemy 2.1's typed result rows expose.

<a id='changelog-0.27.3'></a>
## 0.27.3 (2026-10-21)

### Other changes

- Update certifi to 2026.10.19 and uv to 0.13.4 ([GHSA-6q48-6c7w-9gw2](https://github.com/advisories/GHSA-6q48-6c7w-9gw2), [GHSA-hq85-5cpj-mr62](https://github.com/advisories/GHSA-hq85-5cpj-mr62)). Earlier versions of both trust the `emSign ECC Root CA - G3` root certificate, whose intermediate CAs have compromised private keys. uv is updated in the Dockerfile, CI, and pre-commit configuration as well as `uv.lock`. The rebuilt image also picks up Debian's `ca-certificates` security update ([DSA-6572-1](https://security-tracker.debian.org/tracker/DSA-6572-1)), which removes the same root from the system trust store.
- Include the Dependabot security updates for Mako 1.4.2, PyJWT 2.15.0, tornado 6.5.9, urllib3 2.8.0, and virtualenv 21.7.13.

<a id='changelog-0.27.2'></a>
## 0.27.2 (2026-09-14)

### Other changes

- Update dependencies. Notably, GitPython is updated to 3.1.62, which
  includes the fix for the advisory covered by the pending Dependabot
  security update to 3.1.59.

<a id='changelog-0.27.1'></a>
## 0.27.1 (2026-08-31)

### Bug fixes

- Bounded the length of values serialized into Sentry events
  (`max_value_length=1024`) in both the API and the arq worker. sentry-sdk
  2.x serializes local variables without a length limit, and the Noteburst
  submission path holds the full source of a notebook in the local variables
  of several stack frames, so an uncaught error raised while a page with a
  notebook larger than about 100 KB was in flight produced an event over
  Sentry's 1 MiB ingest limit and was dropped server-side as
  `too_large:event`. Those errors are now reported.

  The bound is not confined to frame locals: sentry-sdk applies it to every
  string in an event, so exception messages, structlog log messages, request
  bodies, tags, and `extra` values are truncated at 1 KiB (measured in bytes,
  with a trailing `...`) too. A clipped value in Sentry — a long pydantic
  `ValidationError`, or a Noteburst or GitHub error body — is this limit at
  work; reporting a truncated error is the deliberate trade for reporting it
  at all.

### Other changes

- Enabled SQLAlchemy pessimistic connection checking (`pool_pre_ping=True`)
  on the database session dependency, following the recommendation added in
  Safir 15.2.0. A connection dropped by the database server while the
  service was idle is now detected and replaced transparently instead of
  failing the next job.

<a id='changelog-0.27.0'></a>
## 0.27.0 (2026-08-13)

### New features

- Times Square now follows GitHub repository renames, repository transfers, and renames of the owning organization or user account. Previously any of these orphaned the repository's pages under their old names. Every repository sync records GitHub's stable numeric repository, owner, and app installation IDs (new `github_repository_id`, `github_owner_id`, and `github_installation_id` page columns), and new webhook handlers for the `repository` *renamed* and *transferred* events and the `installation_target` *renamed* event flip the stored names on the affected pages in a single bulk update keyed on those IDs, so the pages immediately serve from their new URLs. Nothing is re-synced from GitHub and no notebook is re-executed. A repository transferred to an owner outside `TS_GITHUB_ORGS` leaves Times Square's remit and its pages are soft-deleted; after an owner rename, update `TS_GITHUB_ORGS` to the new login (Times Square logs a warning as a reminder). Repository syncs also refuse to run while the pushed repository's `owner/repo` name is still held by pages recorded under a different repository ID, since GitHub recycles a freed name immediately. **Existing deployments must update their GitHub App to subscribe to the Installation target webhook event; it requires no additional permission.**
- Stored GitHub owner and repository names are now reconciled against GitHub once a day. The new `reconcile_github_names` worker cron re-reads every repository behind a live page by its numeric ID and heals any stored names that disagree, catching renames whose webhook Times Square missed. A repository the GitHub App cannot read is logged and left untouched, and one whose current owner is no longer in `TS_GITHUB_ORGS` is reported rather than healed.
- Added a `times-square backfill-github-ids [--dry-run]` CLI command that fills in the numeric GitHub IDs on pages predating ID capture by resolving each repository through the GitHub App API, so renames are handled by ID immediately instead of after each repository's next sync. It is safe to re-run, and repositories the app cannot resolve are logged and skipped. Run it once when deploying this release; see the [Backfilling GitHub numeric IDs](https://times-square.lsst.io/user-guide/github-id-backfill.html) guide.

### Bug fixes

- Fixed the worker's daily cron jobs (`cleanup_scheduled_runs` and the new `reconcile_github_names`) firing every minute of their scheduled hour: arq treats an unset cron field as a wildcard, so declaring only the hour meant sixty runs a day. Both now pin `minute=0`.

<a id='changelog-0.26.0'></a>
## 0.26.0 (2026-08-07)

### New features

- Improvements to the `GET /v1/pages/{page}/html/events` SSE stream:

  - The `GET /v1/pages/{page}/html/events` SSE stream no longer restates unchanged state once a second. A subscriber now receives one initial event reporting the page instance's current execution and rendering state (with null fields when nothing has happened yet), and after that an event only when that state changes. Each terminal execution failure is reported once, and the server still never closes the stream, so a later re-execution — including one that fails the same way — is reported without resubscribing. Keep-alive is left to the SSE comment pings sent every 15 seconds.

  - The events stream now renders and caches a page instance's HTML when it observes a successful execution, exactly as the HTML endpoint does. Subscribers therefore receive the `html_hash` and `html_url` event as soon as the notebook finishes, without any client requesting the HTML endpoint, and the completed job record is cleared so the stream's idle backoff engages afterwards.

  - The events stream's polling now adapts to the page instance it is reporting on. While a notebook execution is in flight, or the state has just changed, the stream keeps polling once a second, so clients see changes as promptly as before. Once a subscription goes idle the interval doubles after each unchanged poll — 1, 2, 4, 8, then 10 seconds — and resets to one second as soon as an execution is queued or the state changes. An idle subscription therefore costs a fraction of the Redis lookups it used to, which matters most for the long-lived streams that dashboards leave open on settled pages.

<a id='changelog-0.25.0'></a>
## 0.25.0 (2026-07-30)

### New features

- `GET /v1/pages/{page}/htmlstatus` now returns a terminal execution-failure result instead of HTTP 500 when Noteburst reports that a notebook could not be executed. The response gains an optional, backward-compatible `execution_error` object (a machine-readable `code` plus a human-readable `title` and `message`) that is null in the normal, pending, and available cases. Failures are cached so a persistently broken notebook is not re-executed on every poll; updating the page or soft-deleting its HTML clears the cached failure, and an in-flight execution always takes precedence. The failure-cache lifetime is configurable with `TS_EXECUTION_FAILURE_LIFETIME` (default: 600 seconds).

- The `GET /v1/pages/{page}/html/events` SSE stream reaches the same terminal execution-failure state, carrying the same optional `execution_error` payload, so a subscribed client can stop and render the failure. This only applies when no HTML is cached for the page instance; with cached HTML available the stream keeps serving it.

- The GitHub YAML config check now validates a notebook sidecar's run schedule at ingest time: the schedule is serialized exactly as it will be stored and its next occurrence is computed. A schedule that cannot be evaluated produces a failure annotation on the sidecar file instead of landing on `main` and breaking later in the scheduler.

### Bug fixes

- GitHub content reads during check-run setup (the `times-square.yaml` fetch, the git tree fetch, and notebook/sidecar blob fetches) now retry transient errors — network/timeout failures and GitHub 5xx responses — up to three times with exponential backoff and jitter, while non-transient errors fail fast. If retries are exhausted, the check run is concluded with an actionable `failure` annotation pointing at the file that could not be read, instead of dangling `in_progress`, and these transient blips no longer fire the Slack "worker exception" alert.

- The shared `httpx.AsyncClient` used for all outbound requests now has an explicit 30-second default timeout (replacing httpx's implicit 5 seconds), configurable via `TS_HTTP_CLIENT_TIMEOUT`. Transient GitHub API slowness no longer trips `httpx.ReadTimeout` during check-run setup.

- The `scheduled_page_run` and `replace_nbhtml` worker tasks now log a structured warning and continue when Noteburst reports a notebook execution failure, instead of raising and posting a generic "worker exception" alert to Slack; the stale Noteburst job record is cleaned up. A genuine contract violation (Noteburst reports success but returns no notebook) still raises loudly.

- Per-notebook timeout annotations in the pull-request notebook-execution check now report the job's real runtime and state. The Noteburst status lookup in the timeout path was never awaited, so every timeout annotation showed a bare message with no runtime.

- Fixed scheduled page execution for recurring schedules that terminate with a `count` rather than an `end` date. The timezone-normalizing validator on schedule-rule datetime fields is now `None`-safe, so the optional `end` field survives the storage round trip. Previously the persisted `"end": null` raised `AttributeError` on every `schedule_runs` cron tick and the page was never scheduled. Affected pages resume on the next tick; no data migration is required.

- The run scheduler now treats a page whose stored recurrence rule set cannot be parsed or evaluated as a per-page configuration error: the page is skipped, all other pages are scheduled as usual, and a warning naming the page and reason is logged once per worker process (re-armed if the schedule heals) — instead of an error-level log and Sentry event on every five-minute tick. Genuinely unexpected errors are still logged as errors.

### Other changes

- GitHub check-run notebook-execution annotations now derive their titles and messages from the same shared execution-outcome formatter as the API's `execution_error` field, so the two cannot drift apart. An expired Noteburst result now reads "Notebook result unavailable" with a prompt to re-run (previously an uninformative message with a literal format placeholder), and a Noteburst response claiming success without a notebook now raises an error instead of being silently ignored.

<a id='changelog-0.24.1'></a>
## 0.24.1 (2026-07-06)

### Bug fixes

- Fixed duplicate directory nodes in the GitHub pages contents tree. When multiple pages shared a multi-segment directory prefix (e.g. `sst/mtm1m3`), each page after the first created a new duplicate directory node instead of being inserted into the existing one. Directory insertion now reuses existing directory nodes at every level of nesting, for both owner-rooted trees and repo-rooted (PR preview) trees.

### Other changes

- Switched the development tooling from tox to nox, using nox-uv to install uv dependency groups in sessions.
- Test, run, and CLI sessions now provision PostgreSQL and Redis with testcontainers instead of docker-compose and tox-docker. The noxfile automatically configures testcontainers for Colima compatibility on macOS.
- Added a `create-migration` nox session that generates Alembic migrations against a temporary PostgreSQL container, replacing the manual docker-compose-based migration workflow.
- Switched from pre-commit to prek for running Git pre-commit hooks.
- Updated to Python 3.14.
- Updated `ruff-shared.toml` to the latest version from the lsst/templates FastAPI Safir app template.

- Refactored service and storage construction around a new `Factory` class in `timessquare.factory`, following the pattern used by Ook and Docverse. Process-wide shared resources (the HTTP client, Redis client, and arq queue) are now held by a `ProcessContext` created once per process. The FastAPI request context provides a factory per request, arq worker tasks build a `WorkerFactory` (a factory variant whose page services are `BackgroundPageService` instances) per task, and CLI commands create a standalone factory with `Factory.create_standalone`. This replaces the service-construction properties on `RequestContext`, the `timessquare.worker.servicefactory` module, and the custom Redis FastAPI dependency.

<a id='changelog-0.24.0'></a>
## 0.24.0 (2026-06-11)

### New features

- Added a `times-square rename-github-owner --old <owner> --new <owner> [--dry-run]` CLI command to rewrite the `github_owner` column on pages after a GitHub org or user rename. Existing rows are looked up by their owner/repo strings, so a rename leaves them orphaned until this command rewrites them. The config setting `TS_GITHUB_ORGS` must also be updated to accept webhook events from the new owner name.

- Docker images are now available for both arm64 and amd64.

### Bug fixes

- Fix type annotations: `to_rrule_freq` method in `SchedulerRule` now returns a `Literal` type instead of an `int`.

<a id='changelog-0.23.0'></a>

## 0.23.0 (2025-06-12)

### Backwards-incompatible changes

- The `dayobs` parameter format now creates an int value in the notebook rather than a string. For example, `mydate = 20250115` instead of `mydate = '20250115'`. This is a better match for the DayObs metadata standard described in [SITCOMTN-032](https://sitcomtn-032.lsst.io).

  Any early adopters of the `dayobs` format will need to update their notebooks. Also consider using the new `dayobs-date` format instead.

### New features

- Added a new `dayobs-date` parameter format. This is similar to the original `dayobs` format in the use of the UTC-12 timezone, but expects dates in the `YYYY-MM-DD` format and assigns the parameters as `datetime.date` values in the notebook. Although this is not the standard usage of `dayobs`, it should be useful for many applications because the ISO 8601 string format is more readable and the `datetime.date` type is more convenient to use in Python code. `dayobs-date` works with dynamic defaults like `dayobs` and standard `date` formats.

<a id='changelog-0.22.0'></a>

## 0.22.0 (2025-06-05)

### Backwards-incompatible changes

- This release requires a database schema migration to `747a655bacf6`.

### New features

- Pages can now be scheduled to run automatically. This is useful for preparing reports and creating dashboards on a regular basis. Scheduled page runs use the page's default parameter values, and replace any pre-cached results. Scheduling works great in combination with dynamic defaults for date parameters, which allows you to compute a notebook for a specific day, while still keeping historical results.

  Schedules are set up in the notebook's YAML sidecar file with the `schedule` and `schedule_enabled` keys. An example of a schedule that runs every day at 08:00 UTC:

  ```yaml
  schedule:
    - freq: "daily"
      hour: 8
      minute: 0
  schedule_enabled: true
  ```

  A more sophisticated schedule that runs on the last day of every month at 23:59 UTC:

  ```yaml
  schedule:
    - freq: "monthly"
      day: -1
      hour: 23
      minute: 59
  schedule_enabled: true
  ```

  More scheduling options are available that can accommodate almost any imaginable cadence.
  See the documentation for details.

<a id='changelog-0.21.1'></a>

## 0.21.1 (2025-05-30)

### Bug fixes

- The `dynamic_default` date syntax for a relative number of weeks/months/years from the current date didn't work in the 0.21.0 release. We fixed that feature and changed the syntax to use `w`, `m`, and `y` for weeks, months, and years respectively. This syntax is similar to how relative numbers of days are treated (for example, `+5d` for 5 days from now). Some examples:

  - `dynamic_default: 1w` for one week from now
  - `dynamic_default: -2m` for two months ago
  - `dynamic_default: 3y` for three years from now

  The promised syntax of `dynamic_default: +1week` from the 0.21.0 release is no longer supported. The `week_end` / `week_start` syntax still uses the full words rather than the first letter abbreviations.

<a id='changelog-0.21.0'></a>

## 0.21.0 (2025-05-29)

### New features

- The new `dayobs` parameter type adds native support for Rubin Observatory's `dayobs` date format. The `dayobs` is a string, `YYYYMMDD`, corresponding to the date in the UTC-12 timezone. This convention is useful because it is a unique identifier for each observing night on Cerro Pachón, and it is used in the Rubin Observatory's data products. To use `dayobs`, create a parameter of type `string` with a format field set to `dayobs`.

  Note that the `date` format is different from `dayobs` in that it uses the ISO 8601 date format (`YYYY-MM-DD`) and is in the UTC timezone.

- Date and `dayobs` parameters can now take a `dynamic_default` value, which causes the default value of that parameter to be a date relative to the date when the page is viewed. To use a dynamic default in a date parameter in a notebook's sidecar YAML file, replace the `default` field with `dynamic_default`. The dynamic default can be:

  - "today"
  - "yesterday"
  - "tomorrow"
  - A relative number of days earlier (e.g., "-5d" for 5 days ago) or later (e.g., "+3d" for 3 days in the future)
  - A relative number of weeks (e.g. "-2week" for 2 weeks ago), months (e.g. "+1month" for 1 month in the future), or years (e.g. "-1year" for 1 year ago)
  - The first day of the week/month/year ("week_start", "month_start", "year_start"), or a number of periods into the past or future (e.g., "-1week_start" for the start of previous week, "+1month_start" for the start of next month).
  - The last day of the week/month/year ("week_end", "month_end", "year_end"), or a number of periods into the past or future (e.g., "-1week_end" for the end of previous week, "+1month_end" for the end of next month).

### Bug fixes

- When an invalid ipynb file is added to a GitHub Check Run, Times Square now catches the error and reports it as a failure in the check run.

<a id='changelog-0.20.1'></a>

## 0.20.1 (2025-05-22)

### Bug fixes

- In the `times-square nbstripout` command, commit to the database on each page migration. Without this, the migration failed when migrating large numbers of notebooks (~2000+).

<a id='changelog-0.20.0'></a>

## 0.20.0 (2025-05-22)

### New features

- Times Square now pre-processes notebooks with [nbstripout](https://github.com/kynan/nbstripout). This has two benefits:

  1. Nbstripout removes the `kernelspec` metadata from notebooks, which can cause issues when a notebook is made with a different kernel than the one that Times Square uses for notebook execution in the Rubin Science Platform. All notebooks now run under the `lsst` kernel.

  2. Nbstripout removes outputs from the notebooks, in cases where outputs are committed to their Git repository. This improves the performance for storing and transferring notebooks in the system.

  Although Times Square now uses nbstripout internally, it is still a good idea for authors to run nbstripout as a pre-commit hook in their own repositories to improve their own development processes.

- The `times-square nbstripout` CLI command provides a way to migrate existing notebooks to the the new stripped format by running `nbstripout` on all notebooks in the database.

### Bug fixes

- Fixed the capitalization of the `lsst` kernel name. Previously it was `LSST`, which is the _display name_, but not the _kernel name_. This is relevant now that [Noteburst uses the specified kernel name to run notebooks](https://github.com/lsst-sqre/noteburst/pull/121).

<a id='changelog-0.19.0'></a>

## 0.19.0 (2025-05-15)

### Backwards-incompatible changes

- This release requires a Alembic database migration (new Alembic revision is `c617718eaf6b`).

### New features

- Improved reporting of notebook execution errors in GitHub check runs.

  - Uncaught exceptions in the notebook now result in a failure of the GitHub check run. The exception message is included in the check run output.

  - For timeouts, we now distinguish between notebook execution timeouts and GitHub check run timeouts.

  - For internal noteburst errors, we now show the full exception class to help with debugging.

- The notebook execution time is now reported in the GitHub check run output. This will help you understand what notebooks may be approaching their timeout limit.

- Notebook execution timeouts are now configurable per notebook. In a notebook's sidecar file, set the timeout under the 'timeout' field. This value can be an integer or float (seconds), or a string with a time interval (e.g., '5m', '1h'). It not set or left to null, the default timeout is used (which is the previous behavior). Use this setting to decrease the timeout for notebooks that are known to run fast, or to attempt to increase the timeout for notebooks that are known to run slow. Notebooks still cannot exceed the timeout in the Noteburst service configuration.

### Other changes

- Adopt uv's dependency-groups and uv.lock for dependency management. This replaces the previous use of pip-tools compile to generate requirement/main.txt and dev.txt files of pinned dependencies.

<a id='changelog-0.18.1'></a>

## 0.18.1 (2025-03-06)

### Bug fixes

- Fix date and datetime parameter support by adding the "format" key to the Pydantic model of the sidecar settings file for pages in GitHub.

<a id='changelog-0.18.0'></a>

## 0.18.0 (2025-02-28)

### Backwards-incompatible changes

- Redis cache keys for page instance HTML models and noteburst job records use a new format based on the URL query string of page instances and display settings. Existing cached data will be ignored, but the new `times-square migrate-html-cache` command is available to migrate cached HTML pages in the old key format to the new one based on URL query strings.

- The Jinja context for rendering templated Markdown cells now uses the native Python types rather than the string representation. This provides more flexibility for template authors to use these values in their templates. For example, a date parameter is a `datetime.date` object rather than a string. A boolean parameter is a `bool` rather than a string.

### New features

- Parameters can now have `date` and `date-time` JSON schema formats. In a notebook, these parameters are rendered as `datetime.date` and `datetime.datetime` objects, respectively.

- Improved reliability of constructing URL query strings in the API by using the new `PageParameterSchema` classes in conjunction with the `PageInstanceId` class and `NbHtmlKey` classes.

- A new `times-square migrate-html-cache` command is available to migrate cached HTML pages in the old key format to the new one based on URL query strings.

### Bug fixes

- Fix getting `date_deleted` from the pages database table.

### Other changes

- Update to Python 3.13
- Adopt uv in the Docker image
- New internal API for page parameters. Each parameter type is now backed by a subclass of `PageParameterSchema`. These types implement methods for casting to Python types, creating JSON-compatible values, query-string compatible values, and listing any Python imports needed to instantiate the native Python type.
- Refactored interface models to the "storage" layer where possible, including the models for settings files in GitHub repositories and models for the GitHub API. This helps clarify the internal domain from external interfaces.

<a id='changelog-0.17.0'></a>

## 0.17.0 (2025-02-05)

### New features

- `GET /v1/github/rendered/{display_path}` that returns a rendered GitHub-backed notebook template. This route provides the same functionality as `GET /v1/pages/{page}/rendered`, but finds the page based on its GitHub URL path. This is an additional path, all existing functionality, including the existing template rendering path, remains unchanged.

  We need to deploy Times Square to environments where some users should not have permissions to execute notebooks, but they should have permissions to render notebook templates for certain GitHub-based notebooks. This will let us configure that access via methods that apply permissions based on URL paths.

<a id='changelog-0.16.0'></a>

## 0.16.0 (2025-01-22)

### New features

- Instrument with Sentry. Don't trace the SSE endpoint because Sentry holds spans in memory as long as the connection is open.

<a id='changelog-0.15.0'></a>

## 0.15.0 (2025-01-15)

### Backwards-incompatible changes

- Migrate the database to use `TEXT` column types where previously we used `VARCHAR` columns with a (now unnecessary) length limit. **This change requires a database migration on deployment**. In Postgres there is no functional or performance difference between `VARCHAR` and `TEXT` columns. This change simplifies the database schema and reduce the risk of future issues with column length limits.

### Bug fixes

- In the `cli` tox environment, fix the name of the executable to be `times-square` rather than `timessquare`.

### Other changes

- Improved the developer documentation for database migration to concretely provide copy-and-paste-able commands for preparing and running database migrations.

<a id='changelog-0.14.0'></a>

## 0.14.0 (2025-01-13)

### Other changes

- Times Square now uses Alembic to manage database schema versioning and migrations.

- Begin SQLAlchemy 2 adoption with the new `DeclarativeBase`, `mapped_column`, and the `Mapped` type.

- Update the `make update` command in the Makefile to use the `--universal` flag with `uv pip compile`.

- Fix type checking issues for Pydantic fields to use empty lists as the default, rather than using a default factory.

- Explicitly set `asyncio_default_fixture_loop_scope` to `function`. An explicit setting is now required by pytest-asyncio.

<a id='changelog-0.13.0'></a>

## 0.13.0 (2024-09-12)

### New features

- Times Square now specifies a timeout for notebook executions with Noteburst. This provides better feedback for notebook executions that have hung, either when rendering new pages for users, for when doing a GitHub Check Run. Currently this timeout is set app-wide with the `TS_DEFAULT_EXECUTION_TIMEOUT` environment variable. The default timeout is 60 seconds. In the future we intend to add per-notebook timeout configuration.

- Times Square enforces a timeout when polling for Noteburst results during a GitHub Check run. This prevents the Check Run from hanging indefinitely if the Noteburst service is unable to time out a notebook execution or fails for any reason. This timeout is configurable via the `TS_CHECK_RUN_TIMEOUT` environment variable. The default timeout is 600 seconds.

<a id='changelog-0.12.0'></a>

## 0.12.0 (2024-09-04)

### New features

- Improved feedback in GitHub Check Runs:

  - If a YAML file has bad syntax causing a parsing error, we now post the YAML error as a check run annotation — including the location of the error in the file.

  - If the notebook has incorrect Jinja templating in its Markdown cells, we now post a check run annotation with the error message and cell number.

### Other changes

- Adopt uv and tox-uv for pinning and installing dependencies
- Pin the tox dependencies with a `requirements/tox.[in|txt]` file
- Adapt configuration for tox-docker version 5's randomized connection ports
- Adopt [ruff-shared.toml](https://github.com/lsst/templates/blob/main/project_templates/fastapi_safir_app/example/ruff-shared.toml) for common SQuaRE ruff configuration.

- The GitHub Check Run service methods are now part of a new `GitHubCheckRunService` class, separate from the `GitHubRepoService`. This internal change helps clarify what functionality is needed for the GitHub Checks functionality, as opposed to syncing data with GitHub repositories.

<a id='changelog-0.11.0'></a>

## 0.11.0 (2024-03-27)

### New features

- New support for background recomputation of a page instance (cached HTML) with the new `DELETE /v1/pages/:page/html?{params}` endpoint. This endpoint triggers a Noteburst computation of the page instance and deletes the currently-cached HTML once that computation is complete. This API provides a way for users to request a recomputation of a page instance without affecting other users that may be viewing that page instance.
- A new server-sent events endpoint for getting updates on the status of a page instance's computation and HTML rendering: `GET /v1/pages/:page/html/events?{params}`. This endpoint should replace the current practice of clients polling the `GET /v1/pages/:page/htmlstatus` endpoint to determine when a page instance's HTML is ready to be displayed. The events endpoint also provides additional metadata, such as the time when the current computation job was queued so that clients can provide more detailed status information to users. This endpoint works well with the new `DELETE /v1/pages/:page/html?{params}` endpoint, as it can provide updates on the status of the recomputation job while still linking to the existing cached HTML.

<a id='changelog-0.10.0'></a>

## 0.10.0 (2024-03-13)

### New features

- We've adopted Safir's `safir.fastapi.ClientRequestError` so that errors like 404 and 422 (input validation) now use the same error format as FastAPI uses for its built-in model validation errors. For parameter errors from endpoints like `GET /v1/pages:page/html` the parameter name is now part of the `loc` field in the error message.
- Times Square and its worker now send uncaught exceptions to a Slack webhook for better error reporting. The webhook URL is set in the `TS_SLACK_WEBHOOK_URL` environment variable.

### Other changes

- Updated to Python 3.12
- Updated to Pydantic 2
- Adopted Ruff for linting and formatting, replacing black, flake8, and isort.
- Switch to using Annotated for Pydantic models and FastAPI path functions.

<a id='changelog-0.9.2'></a>

## 0.9.2 (2023-09-21)

### Bug fixes

- Fix how strings are rendered in the parameters cell of notebooks. Previously string parameters were missing Python quotes. Now parameters are passed to Jinja in their `repr` string forms to be proper Python code.

<a id='changelog-0.9.1'></a>

## 0.9.1 (2023-07-31)

### Bug fixes

- When a page is updated (e.g., from a GitHub pull request merge), the HTML renders for that page are cleared.
- Fixed a bug where updating a page and executing it with defaults would result in two requests to Noteburst.
- Deleting a page now deletes the page's HTML renders.

<a id='changelog-0.9.0'></a>

## 0.9.0 (2023-07-27)

### Backwards-incompatible changes

- New treatment for templating in notebooks. Times Square no longer treats all cells as Jinja templates. Instead, the first cell is considered to be under the control of Times Square for setting variables. When a parameters are rendered into a notebook, the first code cell is replaced with new source that sets the parameter variables to their values. This means that notebook authors can now use that first cell to set and experiment with parameter values for interactive debugging, knowing that Times Square will replace that cell with new values when the notebook is rendered.

### Bug fixes

- Parameter names are now validated against Python keyword names using `keyword.iskeyword()`. This prevents parameter names from shadowing Python keywords.

<a id='changelog-0.8.0'></a>

## 0.8.0 (2023-07-27)

### New features

- Add a new `TS_GITHUB_ORGS` environment variable. This can be set to a comma-separated list of GitHub organizations that can install the Times Square GitHub App and sync notebooks into the Times Square service. This is a an important security feature if the Times Square GitHub App is set to public so that multiple GitHub organizations can sync repositories with Times Square. GitHub webhook handlers filter out events from non-accepted organizations. The `GitHubRepoService` also checks the ownership on initialization.

### Other changes

- Adopt scriv for managing the changelog.
- Adopt ruff for linting, and update the codebase accordingly.
- Adopt the new neophile workflow for managing dependencies.
- Adopt the new `lsst-sqre/build-and-push-to-ghcr` GitHub Action for building and pushing Docker images.
- Adopt the new FastAPI lifespan function for handling start-up and shutdown.
- Create a Sphinx documentation site at `times-square.lsst.io`.

- Add documentation for configuring the Times Square GitHub App, including a sample URL with the app settings built-in.

## 0.7.0 (2023-04-19)

### New features

- Adopt `safir.redis.pydantic` for Redis-backed storage.
- Adopt `safir.github` creating the GitHub App client and modelling of GitHub resources with Pydantic.

### Bug fixes

- Fix handling of disabled pages so that they aren't executed in a GitHub check, and are dropped if they previously existed in the database.

### Other changes

- Update to Python 3.11

### 0.6.0 (2022-08-18)

### New features

- Times Square now exposes information about pages created during GitHub PR check runs:

  - `GET /times-square/api/v1/github-pr/:org/:repo/:sha` provides metadata for a repository's check run in general, such as the contents in the check run and the GitHub pull request or check run.
  - `GET /times-square/api/v1/github-pr/:org/:repo/:sha/:path` provides metadata about a specific notebook.

  Times Square check runs also link to the pull request preview pages published through Times Square's interface in Squareone.

## 0.5.0 (2022-07-04)

### New features

- Times Square now implements two GitHub check runs for pull requests on notebook repositories:

  - The "YAML config" check validates the structure of YAML configuration files, specifically the `times-square.yaml` repository settings as well as the YAML sidecar files that describe each notebook.
  - The "Notebook execution" check actually runs notebooks (given their default parameters) with Noteburst, and ensures that they return without error.

  Together, these features will help contributors to Times Square notebook repositories ensure that their contributions work before they merge pull requests.

## 0.4.0 (2022-05-14)

### New features

- Times Square now supports sourcing Jupyter Notebooks from GitHub repositories, in addition to its original mode of API-sourced notebooks. To do this, Times Square acts as a GitHub App integration, and receives webhook events from GitHub. When the Times Square app is installed in a GitHub repository, or a push to the default branch is accomplished, Times Square syncs Jupyter Notebooks from that repository into its page store.

  Times Square-enabled GitHub repositories feature a `times-square.yaml` file that provides settings for the repository as a whole (such as switching the repository on or off) and setting the root path for notebooks. Each notebook (`ipynb` file) also has a corresponding YAML sidecar file that provides metadata for individual notebooks, including the title, description, tags, authors, and the parameter schemas.

- To efficiently process webhook events, Times Square now operates an arq (Redis-backed) distributed queue.

- New API endpoints:

  - `GET /github/webhook` receives webhook events from GitHub (this should not require Gafaelfawr auth since webhooks are internally authenticated)
  - `GET /v1/github` provides a hierarchical tree of GitHub-backed pages within their GitHub organization, repository, and directory contexts. This endpoint powers Squareone's navigational view.
  - `GET /v1/github/:path` provides the same data as `/v1/pages/:page`, but uses the GitHub _display path_ as the path argument. An example of a display is `lsst-sqre/times-square-demo/matplotlib/gaussian2d`.

  The `GET /v1/github` and `GET /v1/pages/:page` endpoints both include a new `github` field with metadata specific to GitHub-backed pages.

## 0.3.0 (2022-03-31)

### New features

- This release adds a new `/v1/pages/:page/htmlstatus` endpoint that provides information about the availability of HTML for a specific page instance (set of page parameters). The Times Square UI monitors this endpoint to determine if an HTML rendering is available and when to refresh the iframe element displaying the HTML rendering.

- The `htmlstatus` endpoint includes a SHA256 hash of the HTML, which is now stored alongside the HTML in the Redis cache. This hash can be used to invalidate expired HTML renderings for pages with a finite time-to-live setting.

- This release adds a new `times-square reset-html` command to the command line interface for clearing the Redis cache of HTML renderings (primarily useful during development).

## 0.2.0 (2022-03-15)

### New features

- Set up the `/v1/` HTTP API, along with core services, domain models and storage for managing pages and interfacing with Noteburst for notebook execution.

## 0.2.0 (2022-03-15)

### New features

- Set up the `/v1/` HTTP API, along with core services, domain models and storage for managing pages and interfacing with Noteburst for notebook execution.

## 0.1.0 (2021-11-17)

### New features

- Initial application set up.
