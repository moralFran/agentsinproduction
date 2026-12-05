# V8: answer key proven in three states (29/11/2026)

**20 of 20 bug cases proven** (12 Python, 8 Go); details in `summary-python.md` and `summary-go.md`. Proof: the test
passes on the commit before the PR (or the tested code was born in the PR), fails on the PR for the expected reason, and
passes with the fix. The external review of 29/11 is applied (sigstore with an adapted test, connect-go with
`TestConnectionReset`, aws with 20 repetitions).

**Strength of each proof (my reading):**
- **A, complete (16):** base passes → PR fails for the expected reason → the same tree with only the fix passes:
  black-5610, black-5627, celery-10646, celery-10756, django-21254, django-22039, pydantic-13518, tox-4281, w3lib-291,
  connect-go-985, connect-go-1053, caddy-8284, aws-sdk-go-base-1496, tailscale-21359, sigstore-2355, grpc-go-9226.
- **B, with a caveat (4):** prometheus-19502 and cibuildwheel-3017 (no base: the tested code was born in the PR);
  virtualenv-3417 (the "fix" state is the fix commit, 204 commits later, not only its diff); pipx-2229 (both). In all
  four, the failure on the PR is the described bug.
- The PR → fix link is weak in the text (tox, grpc-go), but the base → PR transition shows the failure came from the PR.

Controls (8): not proven yet; they are "no known bug" according to the search, never "no bugs".
