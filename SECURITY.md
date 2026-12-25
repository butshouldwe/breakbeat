# Security

Breakbeat is pre-1.0. Only the latest release is supported, and fixes land on `main`.

## Report a vulnerability

Report it privately through GitHub's private vulnerability reporting:
<https://github.com/butshouldwe/breakbeat/security/advisories/new>.
Do not open a public issue for a vulnerability.

Include the model or the text that triggers the problem, and what the page then does.

## What happens next

The times count from the day that we receive your report.

- Within 7 days, you get an answer.
- Within 30 days, a report of high or critical severity gets a fix, or a plan for one.
- Within 90 days, we disclose the problem together with you.

## Scope

In scope: a name or a value from a model that runs as code in the page, and a page that makes a network
request.

A page that says "Holds" for a design that the checker did not prove is a serious bug, but not a
vulnerability. The [bug form](https://github.com/butshouldwe/breakbeat/issues/new?template=bug.yml) is the
place for it. Report a problem in Blood or in its `verify` package to the
[Blood project](https://github.com/anomalyco/blood).
