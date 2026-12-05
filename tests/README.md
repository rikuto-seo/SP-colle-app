# UI checks

White-header acceptance: `check_header_browser.py --baseline PATH_TO_PREVIOUS_GROUP_THEME_CSS`.
It checks all three groups at 390px/1440px with Chrome and WebKit, including
authenticated add/collection, guest invitation, LP arrival, contrast, layout
preservation and menu operation. See `docs/header-readability.md`.

Final group-theme and PostgreSQL acceptance checks are documented in
`docs/guest-final-acceptance.md`. `check_group_theme_browser.py` covers Chrome and
Playwright WebKit; it does not claim iOS/Android hardware coverage.
`check_postgres_acceptance.py` starts and stops its own new loopback PostgreSQL 17
cluster and never reads `.env` or accepts an existing database URL.

Guest entry, deferred authentication, draft restoration and atomic save checks:

```powershell
& myenv/Scripts/python.exe -B -X utf8 -m unittest discover -s tests -p 'test_guest_flow.py'
& myenv/Scripts/python.exe -B -X utf8 tests/check_guest_browser.py
```

See `docs/guest-acquisition-flow.md` for the access policy, migration, analytics,
remaining staging checks and rollback steps. Browser screenshots and results are
saved in `%TEMP%/spcolle-guest-review`. The browser test uses a synthetic database,
blocks Firebase/GA traffic, and never imports `app.py` or `.env`.

Free-service access, signup, upload and billing-retirement checks:

```powershell
& myenv/Scripts/python.exe -X utf8 -m unittest discover -s tests -p 'test_free_service.py'
& myenv/Scripts/python.exe -X utf8 -m unittest discover -s tests -p 'test_retire_billing.py'
```

See `docs/free-service.md` for the free-service behavior and legacy billing migration.

Trade integration and migration checks:

```powershell
& myenv/Scripts/python.exe -X utf8 -m unittest discover -s tests -p 'test_trade*.py'
```

See `docs/trade-marketplace.md` for the local browser fixture and DB migration steps.

These checks render the real Jinja templates using synthetic data. They do not
import `app.py`, read `.env`, connect to the database, or invoke Firebase/Stripe.

Template checks (Jinja2 is already an application dependency):

```powershell
python -m unittest discover -s tests -p test_design_templates.py
```

Optional browser checks require Flask and Playwright:

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/check_design_browser.py
```

Screenshots and the JSON results go to `%TEMP%/spcolle-design-review`. Use
`--output DIRECTORY` to choose another location, or `--browser PATH` to use an
existing Chromium executable. The suite checks narrow/wide layouts, dark mode,
JavaScript errors, page overflow, navigation, keyboard access, detail modals,
search suggestions, and the public DB filter. Auth and analytics requests are
blocked; all fixture API calls are local. Real login, uploads, billing, and data
updates need a separate integration check in a test environment.

Photo-type and trade-picker browser checks also save their images under `%TEMP%`
(`spcolle-photo-type-order-review` and `spcolle-trade-picker-review`). Generated
screenshots, comparison exports and promotional images are not kept in the repo.
