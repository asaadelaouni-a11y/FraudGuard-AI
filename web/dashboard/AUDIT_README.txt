Run from project root: .\.venv\Scripts\python.exe web/dashboard/apply_audit.py
Then run Django checks and tests: python web/dashboard/manage.py check; python web/dashboard/manage.py test fgweb.test_audit
Flask must run on localhost:5001 for live reports.
The patch does not modify databases, models or .env.
