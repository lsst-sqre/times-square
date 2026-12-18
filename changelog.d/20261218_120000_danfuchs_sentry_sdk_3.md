### Backwards-incompatible changes

- Sentry is now configured with the standard `SENTRY_DSN`, `SENTRY_ENVIRONMENT`, and `SENTRY_TRACES_SAMPLE_RATE` environment variables used by other Safir applications, instead of `TS_SENTRY_DSN`, `TS_ENVIRONMENT_NAME`, and `TS_SENTRY_TRACES_SAMPLE_RATE`. The Phalanx chart must be updated to set them, or Sentry reporting is silently disabled.

### Bug fixes

- Include the Times Square version as the release in Sentry events.

### Other changes

- Update to version 3 of the Sentry SDK and Safir 17, and initialize Sentry with `safir.sentry.initialize_sentry`. Cookies, request bodies (including uploaded notebooks), user information from requests, and the values of local variables in stack traces are no longer sent to Sentry. Messages logged at the error level still create Sentry events, which the Sentry SDK no longer does by default.
