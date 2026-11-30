# Information Station

One or two sentences: a Django news platform where journalists publish
articles, editors approve them, and readers subscribe and get emailed.

## Features
- Reader: browse, subscribe to publishers and journalists, subscribed feed
- Journalist: write, edit and delete own articles, newsletters
- Editor: review queue, approve, edit and delete any article or newsletter
- Email to subscribers on approval, plus a log to /api/approved/
- REST API with token authentication

## Tech stack
Python, Django 6.1, Django REST Framework, MariaDB, requests

## Project structure
- information_station/  settings and root URLs
- user_station/         custom user, roles, registration, login, password reset
- news_station/         publishers, articles, newsletters, views, API, signals

## Setup
1. Clone the repo
2. Create and activate a virtual environment (PowerShell)
3. pip install -r requirements.txt
4. Create the MariaDB database and user (SQL block, placeholder password)
5. Copy .env.example to .env and fill in the values
6. python manage.py migrate
7. python manage.py createsuperuser
8. python manage.py runserver

## Environment variables
Table or list of every variable in .env.example and what it is for
(DB_*, SECRET_KEY, APPROVED_API_KEY).

## Roles and permissions
Table: Reader, Journalist, Editor against view, add, change, delete.
How to create an editor: select the user in the admin, choose the
"Make selected users editors" action.

## Approval workflow
Short paragraph: pending, editor approves, signal emails subscribers
(console backend in development) and POSTs to /api/approved/.

## REST API
- How to get a token (POST /api/token/)
- Endpoint table: method, path, who may use it
- One example request with the Authorization: Token header

## Running the tests
python manage.py test
One line on what is covered (roles, subscriptions, signal with mocks).

## Design decisions
- Independent articles (no publisher) are published immediately
- Editors are created by an administrator, not through registration
- Many-to-many fields are cleared for the wrong role, not set to None
- A journalist's edit sends a publisher article back for approval
- Other people's articles return 404, not 403
- Only readers can subscribe
- Password reset is an extra, not in the brief

## Known limitations
- Re-approving an edited article emails subscribers again
- Clearing the publisher on a pending article makes it independent

## Screenshots / ERD
Links or images: ERD, a few pages, a Postman request.