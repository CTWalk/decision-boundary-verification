from hypothesis import settings

# Deterministic for CI: same examples every run, no example database on disk.
settings.register_profile(
    "ci",
    derandomize=True,
    database=None,
    deadline=None,
    max_examples=300,
    report_multiple_bugs=False,
    print_blob=False,
)
settings.load_profile("ci")
