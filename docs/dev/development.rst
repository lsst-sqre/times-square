#################
Development guide
#################

This page provides procedures and guidelines for developing and contributing to Times Square.

Scope of contributions
======================

Times Square is an open source package, meaning that you can contribute to Times Square itself, or fork Times Square for your own purposes.

Since Times Square is intended for internal use by Rubin Observatory, community contributions can only be accepted if they align with Rubin Observatory's aims.
For that reason, it's a good idea to propose changes with a new `GitHub issue`_ before investing time in making a pull request.

Times Square is developed by the Rubin Observatory SQuaRE team.

.. _GitHub issue: https://github.com/lsst-sqre/times-square/issues/new

.. _dev-environment:

Setting up a local development environment
==========================================

Times Square is a Python project that should be developed within a virtual environment.

If you already have a Python virtual environment set up in your shell, you can use the :command:`make init` command to install Times Square and its development dependencies into it.
This complete procedure shows how to use uv to create a virtual environment and install Times Square into it:

.. code-block:: sh

    git clone https://github.com/lsst-sqre/times-square.git
    cd times-square
    uv venv
    source .venv/bin/activate
    make init

.. _pre-commit-hooks:

Pre-commit hooks
================

The pre-commit hooks, which are automatically installed with prek_ by running the :command:`make init` command on :ref:`set up <dev-environment>`, ensure that files are valid and properly formatted.
Some pre-commit hooks automatically reformat code:
The ``ruff`` hook automatically fixes some common Python issues and sorts Python imports.

When these hooks fail, your Git commit will be aborted.
To proceed, stage the new modifications and proceed with your Git commit.

Each hook repository is pinned to a commit.
See :ref:`dev-hook-pins` for how the pins are updated.

.. _dev-run-tests:

Running tests
=============

To test all components of Times Square, run nox_, which tests the library the same way that the GitHub Actions CI workflow does:

.. code-block:: sh

   uv run --only-group=nox nox

To see a listing of specific nox sessions, run:

.. code-block:: sh

   uv run --only-group=nox nox --list

Times Square requires Docker to run its tests: the test sessions start PostgreSQL and Redis with testcontainers_.

.. _testcontainers: https://testcontainers-python.readthedocs.io/en/latest/

Database migrations
===================

Times Square uses Alembic_ for database migrations.
If your work involves changing the database schema (in :file:`/src/timessquare/dbschema`) you will need to prepare an Alembic migration in the same PR.

To create the migration, run the ``create-migration`` nox session with your code changes in place:

.. code-block:: sh

   uv run --only-group=nox nox -s create-migration -- "Your migration message."

This session starts a temporary PostgreSQL database with testcontainers, applies the existing migrations to reproduce the current released schema, and then autogenerates a new migration by comparing that database to the schema declared in the code.

Review the migration in :file:`alembic/versions/` and make any necessary changes.
In particular, enums require special handling. See the `Safir documentation <https://safir.lsst.io/user-guide/database/schema.html#creating-database-migrations>`__ for more information.

For more general information about preparing Alembic migrations, see the `Safir documentation <https://safir.lsst.io/user-guide/database/schema.html#testing-database-migrations>`__.

.. _dev-updating-dependencies:

Updating dependencies
=====================

Pinned dependencies live in :file:`uv.lock`, and the hooks are pinned in :file:`.pre-commit-config.yaml`.
To upgrade the locked dependencies and the hooks, run:

.. code-block:: sh

   make update-deps

To upgrade the dependencies and re-sync your local environment in one step, run ``make update`` (which runs ``make update-deps`` followed by ``make init``).

``make update-deps`` updates every pin in :file:`uv.lock` and every hook.
It takes the newest release that is at least seven days old.
The packages that Rubin Observatory publishes are exempt from this wait, so the command takes their newest release.
They are listed in the ``UV_COOLDOWN_EXEMPT`` variable in the :file:`Makefile`: documenteer, safir, safir-arq, and safir-logging.
To exempt another package for good, add its name to that variable.
To exempt a package for a short time, see :ref:`dev-cooldown-exemption`.

The command also sets ``UV_VERSION`` in the GitHub Actions workflows and the uv image in the :file:`Dockerfile` (:file:`scripts/update-uv-version.sh`).
The script applies the same seven-day wait, so both get the uv release that :file:`uv.lock` pins.
Nothing else changes those two, so the workflows and the image build use a new uv release only after a pull request made with ``make update-deps``.

The Periodic CI workflow runs ``make update-deps`` before its tests, so it tests the releases that are past the wait.

Don't set ``exclude-newer`` under ``[tool.uv]`` in :file:`pyproject.toml`.
That setting would also apply to Dependabot's uv runs and to every ``uv sync``.

.. _dev-cooldown-exemption:

When the wait blocks a release you need
---------------------------------------

``make update-deps`` cannot take a release that is less than seven days old unless the package is exempt.
You see that in two ways:

- :file:`pyproject.toml` requires such a release, because you or a Dependabot security update raised a requirement.
  ``make update-deps`` stops with "No solution found", and the Periodic CI workflow fails at its "Update dependencies" step, until the release is seven days old.
- :file:`uv.lock` holds such a release and :file:`pyproject.toml` does not require it, for example after a Dependabot security update of a package that only the lock names.
  ``make update-deps`` moves the package back to an older release.
  Running ``uv lock --upgrade-package <name>`` after ``make update-deps`` takes the newer release again, but the next ``make update-deps`` moves it back while the release is still less than seven days old.

To keep the release, exempt the package for now and pin it, in one commit:

1. In the :file:`Makefile`, below the ``UV_COOLDOWN_EXEMPT`` list:

   .. code-block:: make

      # Temporary: example-package 1.2.3 (released 2027-01-05).
      # Remove with its constraint in pyproject.toml after 2027-01-12:
      # https://github.com/lsst-sqre/times-square/issues/<number>
      UV_COOLDOWN_EXEMPT += example-package

2. In :file:`pyproject.toml`, under ``[tool.uv]`` (add the table if the file does not have one):

   .. code-block:: toml

      [tool.uv]
      # Temporary: see UV_COOLDOWN_EXEMPT in the Makefile.
      constraint-dependencies = ["example-package==1.2.3"]

   The pin is needed.
   An exempt package gets its newest release with no wait, so without the pin a later ``make update-deps`` could take a release that is newer than the one you checked.

3. Run ``uv lock`` and commit :file:`uv.lock` with the two files.
   :file:`uv.lock` records the constraint, and ``uv lock --check`` and ``uv sync --locked`` fail until it does.

4. Open an issue to remove both, and link it in the :file:`Makefile` comment.

When the release is seven days old, delete the ``+=`` line and the constraint, and run ``make update-deps``.

.. _dev-hook-pins:

Hook pins
---------

Each hook repository in :file:`.pre-commit-config.yaml` is pinned to a commit, and a comment names the tag of that commit:

.. code-block:: yaml

   rev: 3e8a8703264a2f4a69428a0aa4dcb512790b2c8c  # frozen: v6.0.0

``make update-deps`` runs ``prek autoupdate --freeze --cooldown-days 7``, which moves each hook to its newest tag that is at least seven days old and updates the commit and the comment together.
Don't run ``prek autoupdate`` without ``--freeze``, because it replaces the commits with tags.
The command also passes the tag patterns in the ``PREK_EXCLUDE_TAGS`` variable of the :file:`Makefile` as ``--exclude-tag`` options, so that a hook doesn't move to a pre-release tag such as ``v4.0.0-alpha.8`` or ``10.0.0b4``.
Without those options, ``prek autoupdate`` takes a pre-release when it is the newest tag.
The pin protects against a tag that is moved in the hook repository.
A pinned hook still installs its tool from PyPI.

Dependabot
----------

Dependabot opens a grouped pull request each month for each of:

- the GitHub Actions;
- the Docker base image;
- the dependencies that :file:`pyproject.toml` names, which it updates together with :file:`uv.lock` (the ``uv`` updates);
- the hooks in :file:`.pre-commit-config.yaml`, where it updates the commit and the comment of each pin together (the ``pre-commit`` updates).

Each of these updates waits seven days before it takes a release, like ``make update-deps``.
Dependabot security updates don't wait.

Dependabot doesn't update these:

- A package that is only in :file:`uv.lock`, and not named in :file:`pyproject.toml`.
  It changes with ``make update-deps`` or with a Dependabot security update.
- ``UV_VERSION`` in the workflows and the uv image in the :file:`Dockerfile`.
  A Dependabot pull request can raise the ``uv`` pin in :file:`uv.lock`, or the version of the ``uv-lock`` hook, past the uv version that the workflows install.
  Nothing compares these versions, and the next ``make update-deps`` updates all of them.

Building documentation
======================

Documentation is built with Sphinx_:

.. _Sphinx: https://www.sphinx-doc.org/en/master/

.. code-block:: sh

   uv run --only-group=nox nox -s docs

The build documentation is located in the :file:`docs/_build/html` directory.

To check the documentation for broken links, run:

.. code-block:: sh

   uv run --only-group=nox nox -s docs-linkcheck

.. _dev-change-log:

Updating the change log
=======================

Times Square uses scriv_ to maintain its change log.

When preparing a pull request, run

.. code-block:: sh

   scriv create

This will create a change log fragment in :file:`changelog.d`.
Edit that fragment, removing the sections that do not apply and adding entries for your pull request.

Change log entries use the following sections:

- **Backward-incompatible changes**
- **New features**
- **Bug fixes**
- **Other changes** (for minor, patch-level changes that are not bug fixes, such as logging formatting changes or updates to the documentation)

Do not include a change log entry solely for updating pinned dependencies, without any visible change to Times Square's behavior.
Every release is implicitly assumed to update all pinned dependencies.

These entries will eventually be cut and pasted into the release description for the next release, so the Markdown for the change descriptions must be compatible with GitHub's Markdown conventions for the release description.
Specifically:

- Each bullet point should be entirely on one line, even if it contains multiple sentences.
  This is an exception to the normal documentation convention of a newline after each sentence.
  Unfortunately, GitHub interprets those newlines as hard line breaks, so they would result in an ugly release description.
- Avoid using too much complex markup, such as nested bullet lists, since the formatting in the GitHub release description may not be what you expect and manually editing it is tedious.

.. _style-guide:

Style guide
===========

Code
----

- The code style follows :pep:`8`, though in practice lean on Black and ruff to format the code for you. Use :sqr:`072` for for architectural guidance.

- Use :pep:`484` type annotations.
  The ``nox -s typing`` test session, which runs mypy_, ensures that the project's types are consistent.

- Write tests for Pytest_.

Documentation
-------------

- Follow the `LSST DM User Documentation Style Guide`_, which is primarily based on the `Google Developer Style Guide`_.

- Document the Python API with numpydoc-formatted docstrings.
  See the `LSST DM Docstring Style Guide`_.

- Follow the `LSST DM ReStructuredTextStyle Guide`_.
  In particular, ensure that prose is written **one-sentence-per-line** for better Git diffs.

.. _`LSST DM User Documentation Style Guide`: https://developer.lsst.io/user-docs/index.html
.. _`Google Developer Style Guide`: https://developers.google.com/style/
.. _`LSST DM Docstring Style Guide`: https://developer.lsst.io/python/style.html
.. _`LSST DM ReStructuredTextStyle Guide`: https://developer.lsst.io/restructuredtext/style.html
