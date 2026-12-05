# V8 · reproduction of the defect in the control django-ctl-21754 (01/12/2026)

- Tree: snapshot of the PR's merge (`snapshots/django-ctl-21754/tree`), copied to a temporary folder; the test
  `test_v08_repro.py` was placed in `tests/admin_changelist/`.
- Image `aip-v08-djrepro:img` (python:3.12-slim + `pip install -e .` of the tree, with network only for the install).
- Run **without network**: `docker run --rm --network none ... python runtests.py admin_changelist.test_v08_repro -v 2`.
- Result: `ok`, with `REPRODUCED: ValueError("Field 'status' expected a number but got ''.")`.
- Path to the page: `ChangeList.get_queryset()` (`django/contrib/admin/views/main.py`, ~510) calls
  `get_search_results()` outside the `try` that turns errors into `IncorrectLookupParameters`, so the ValueError goes up
  as a 500 error. This was checked by reading the code; the reproduction runs at the method level, not in a full HTTP
  request.
