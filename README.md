# Saar SaaS API

A Django REST API starter with email-based JWT authentication, organizations,
membership roles, tenant-scoped projects, and subscription plan limits.

## Windows setup

1. Install Python and PostgreSQL.
2. From the project folder, create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies and create your local environment file:

   ```powershell
   python -m pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

4. Edit `.env` with a unique `SECRET_KEY` and the credentials for a PostgreSQL
   database you have created. Do not commit `.env`.
5. Apply migrations and start the development server:

   ```powershell
   python manage.py migrate
   python manage.py runserver
   ```

For local invitations, email is written to the development console. Celery runs
tasks eagerly while `DEBUG=True`, so Redis is not needed for this development
workflow. In production, configure a mail provider and Redis, then run a worker
in a separate terminal:

```powershell
celery -A config worker --loglevel=INFO --pool=solo
```

Redis is also the shared production cache for DRF throttling. Provide a Redis
URL reachable by both the web application and Celery worker.

The API root is `http://127.0.0.1:8000/`. The `api.http` file contains sample
registration, login, project, and organization requests. Install the VS Code
REST Client extension to run them from the editor.

Authenticated invitation endpoints:

- `POST /api/invitations/send/` with `organization_id`, `email`, and `role`
  (`MEMBER` or `ADMIN`); only that organization's owners/admins can invite.
- `POST /api/invitations/accept/` with the invitation `token`; the logged-in
  user's email must match the invitation.

## Tests

Run the test suite against an in-memory SQLite database:

```powershell
python manage.py test --settings=config.test_settings
```

This avoids requiring PostgreSQL permission to create a test database. To run
tests against PostgreSQL instead, the configured database user must be allowed
to create test databases.

## Current scope

The API includes organization and project RBAC and Free/Pro/Enterprise
subscription metadata with a three-project limit for organizations without an
active paid plan. Invitations expire after seven days and are accepted by
authenticated users whose email matches the invite. Invitation emails use
Celery tasks. Production settings enable HTTPS and secure cookies when
`DEBUG=False`; configure TLS termination, Redis, SMTP, allowed hosts, and a
production secret key before deployment. Stripe checkout and webhooks are not
implemented.
