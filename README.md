# Information Station

A Django news platform where journalists publish articles, editors approve
them, and readers subscribe to specific journalists and/or publications
and approved articles are emailed to them. Publishers register on the site
and manage their own editors and journalists.


# Planning

All planning can be found in the Planning folder in the root directory.


# Features

- Register as a Reader, Journalist, Editor or Publisher
- Log in as any of these roles
- Reader: browse, subscribe to publishers and journalists, subscribed articles via the API
- Journalist: write, edit and delete own articles and newsletters
- Editor: review queue, approve, edit and delete any article or newsletter under their publication
- Publisher: registers the publication, then adds and removes its own editors and journalists
- Email to subscribers on approval, plus a log to /api/approved/
- REST API with token authentication


# Requirements

Python 3.12 or newer,
Django 6.1.2,
MariaDB 10.11 or newer,
Git (any up to date version)

Install the dependencies **only** from `requirements.txt` (step 3 below), so
your versions match the ones the project was built and tested with.


# Project structure
- information_station/  settings and root URLs
- user_station/         custom user, roles, registration, login, password reset
- news_station/         publishers, articles, newsletters, views, API, signals


# Setup (venv)

Every step has commands you can copy and paste. Run them in a terminal
(PowerShell on Windows, Terminal on macOS or Linux).

## 1. Get the code and enter the project directory

Open your CommandPrompt/PowerShell in the directory you wish to install
and enter in the following:
```
git clone https://github.com/garethhalk94-jpg/Information-Station.git
cd Information-Station
```

`git clone` downloads the project into a new folder.
`cd` moves you into the project folder, the one that contains `manage.py`. 
Check you are in the right directory: enter the following and the list that
shows must include `manage.py`.

**Windows (PowerShell)**

```
dir
```

**macOS or Linux**

```
ls
```
**Stay in this folder for all the steps below.**

## 2. Create and activate a virtual environment

The command below creates a folder called `venv` **inside the project folder**.
It keeps this project's packages separate from the rest of your computer.

**Windows (PowerShell)**
```
python -m venv venv
venv\Scripts\Activate
```

**macOS or Linux**
```
python3 -m venv venv
source venv/bin/activate
```

When it works, `(venv)` appears at the start of your terminal line.

## 3. Installing Requirements

```
python -m pip install -r requirements.txt
```

If `mysqlclient` fails to install on macOS or Linux, it needs a few system
packages first:

```
# macOS (Homebrew)
brew install mysql-client pkg-config

# Debian or Ubuntu
sudo apt install python3-dev default-libmysqlclient-dev build-essential pkg-config
```

Then run the install command again.

## 4. Create the Database and User

You need MariaDB installed and running.

### 1. Open a MariaDB prompt:
- **Windows:** Start menu, then **MariaDB CommandPrompt**. 
    It asks you for the root password you chose when you installed MariaDB.
    Alternatively you can use `mysql -u root -p` in your CommandPrompt/PowerShell.
- **macOS:** `mysql -u root -p`
- **Linux:** `sudo mysql`

### 2. Enter the following, making sure to change `your-password-here` with a password of your choice.
**IMPORTANT:** Use the **same** password for `DB_PASSWORD` in the `.env` file in Step 5.

```sql
   CREATE DATABASE information_station CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'information_station_user'@'localhost' IDENTIFIED BY 'your-password-here';
   GRANT ALL PRIVILEGES ON information_station.* TO 'information_station_user'@'localhost';
   GRANT ALL PRIVILEGES ON test_information_station.* TO 'information_station_user'@'localhost';
   FLUSH PRIVILEGES;
```

### 3. Type `exit` to leave the prompt.

## 5. Create your `.env` file

The `.env` file holds your private settings. It is not stored in Git.
**IMPORTANT:** `DB_PASSWORD` must match the password used in Step 4.

**Windows (PowerShell)**
```
Copy-Item .env.example .env
```

**macOS or Linux**
```
cp .env.example .env
```

Generate the SECRET_KEY and copy the line it prints:
```
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
```

Generate the APPROVED_API_KEY and copy the line it prints:
```
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Open `.env` in a text editor and fill it in:
```
SECRET_KEY='paste-the-generated-key-here'
DB_NAME=information_station
DB_USER=information_station_user
DB_PASSWORD=the-password-you-chose-in-step-4
DB_HOST=127.0.0.1
DB_PORT=3306
APPROVED_API_KEY='paste-the-generated-api-key-here'
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
```

Keep the single quotes around the secret key, and no spaces around `=`.


## 6. Create the tables
```
python manage.py migrate
```

No other set-up is needed. The **Readers**, **Journalists**, **Editors** and
**Publishers** groups are created automatically the first time someone
registers.

## 7. Create an administrator (optional)
Publishers, editors and journalists are all created through the website
(see "First-time set-up" below). The administration panel,
`127.0.0.1:8000/admin/`, is only for maintenance, such as correcting or
removing data. To use it you need an administrator:

```
python manage.py createsuperuser
```
... and follow the prompts.

## 8. Start the site
```
python manage.py runserver
```

Open http://127.0.0.1:8000/ in your browser. Stop the server with `Ctrl+C` in the terminal.

# Setup (Docker)

Use this instead of the venv steps above if you have Docker installed.
You do **not** need MariaDB on your machine. Docker runs it. Python is
only needed to generate the keys in step 2.

## 1. Get the code
```
git clone https://github.com/garethhalk94-jpg/Information-Station.git
cd Information-Station
```

## 2. Create your `.env` file
Follow **step 5 of the venv setup** to create `.env` and generate
`SECRET_KEY` and `APPROVED_API_KEY`. Choose any `DB_PASSWORD`; Docker
creates the database and user from these values. Keep the single
quotes around the keys, because they can contain `$`.

## 3. Build and start the containers
```
docker compose up --build
```

The first build takes a few minutes. When you see
`Starting development server at http://0.0.0.0:8000/`, the site is
running. The database tables are created automatically when the
container starts. Emails sent to subscribers are printed in this terminal.

## 4. Open the site
Go to http://127.0.0.1:8000/ in your browser, then continue with
**First-time set-up** below.

On Docker Playground, set `ALLOWED_HOSTS=*` in `.env` and open the
**8000** link that appears at the top of the page.

To create an administrator (optional), open a second terminal in the
same folder and run:
```
docker compose exec web python manage.py createsuperuser
```

## Stopping and restarting
- Stop: `Ctrl+C`, or `docker compose down` from another terminal.
- Start again: `docker compose up` (`--build` is only needed after code changes).
- Wipe the database and start fresh: `docker compose down -v`

## First-time set-up

Everything below is done on the website. No administrator is needed.

1. Open the **Register** page and create a **Publisher** account. Enter the
   publisher's name. This creates the publication and a manager account for it.
2. Register the people who will work for it, each with their own account:
   journalists as **Journalist** and editors as **Editor**.
3. Log in as the Publisher and open **Manage Publisher**. Add each editor and
   journalist by username. They can be removed from the same page.
   - A journalist can only publish under a publisher they have been added to.
     Journalists can write for more than one publisher, and can also publish
     independently.
   - An editor belongs to one publisher only and sees only that publisher's
     articles. Until a publisher adds them, an editor's Review Queue is empty.
4. Log in as a journalist, write an article for the publisher, then log in as
   the editor and approve it from the **Review Queue**.

Readers register as **Reader** and can then subscribe to publishers and
journalists.

## Environment variables
Copy `.env.example` to `.env` and fill in these values:

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Django's secret key (generated in step 5) |
| `DB_NAME` | MariaDB database name (`information_station`) |
| `DB_USER` | MariaDB user created in step 4 |
| `DB_PASSWORD` | Password for that user |
| `DB_HOST` | Database host (`127.0.0.1`; Docker sets this to `db` automatically) |
| `DB_PORT` | Database port (`3306`) |
| `APPROVED_API_KEY` | Shared key sent in the `X-API-Key` header when an approved article is logged to `/api/approved/` |
| `DEBUG` | `True` for development (keeps CSS working with runserver) |
| `ALLOWED_HOSTS` | Comma-separated hostnames, e.g. `localhost,127.0.0.1` (`*` on Docker Playground) |

## Roles and permissions
| Role | View | Add | Change | Delete |
|---|---|---|---|---|
| Reader | Articles, Newsletters | – | – | – |
| Journalist | Articles, Newsletters | Articles, Newsletters | Own | Own |
| Editor | Articles, Newsletters | Newsletters | Articles of their publisher, Newsletters | Articles of their publisher, Newsletters |
| Publisher | Articles, Newsletters | – | – | – |

A Publisher account also manages its own staff: it can add and remove its
editors and journalists on the **Manage Publisher** page.

Each role has a group (Readers, Journalists, Editors, Publishers). A user's
group is set from their role every time they are saved. Anyone can register as
any of the four roles, and a publisher then assigns its editors and
journalists (see "First-time set-up").

## Approval workflow
1. A journalist submits an article. If it has a publisher it starts as
   pending. Independent articles are approved automatically.
2. An editor of that publisher opens the **Review Queue** and approves it.
3. Saving the approval triggers a signal that emails the article to
   subscribers of the journalist or publisher (printed in the terminal in
   development) and POSTs it to `/api/approved/`, which logs it.
4. If a journalist later edits a publisher article, it returns to pending.


## REST API
Get a token, then send it with every request:

```
curl -X POST http://127.0.0.1:8000/api/token/ -d "username=reader1&password=yourpassword"
curl http://127.0.0.1:8000/api/articles/ -H "Authorization: Token <your-token>"
```

| Method | Path | Who may use it |
|---|---|---|
| POST | `/api/token/` | Anyone with an account |
| GET | `/api/articles/` | Any logged-in user (approved articles) |
| POST | `/api/articles/` | Journalists |
| GET | `/api/articles/subscribed/` | Readers (their subscriptions only) |
| GET | `/api/articles/<id>/` | Any logged-in user |
| PUT, PATCH | `/api/articles/<id>/` | The author, or an editor of the article's publisher |
| DELETE | `/api/articles/<id>/` | The author, or an editor of the article's publisher |
| GET | `/api/newsletters/` | Any logged-in user |
| GET | `/api/publishers/` | Any logged-in user |
| POST | `/api/approved/` | The site itself (requires `X-API-Key`) |

## Documentation
Sphinx documentation is in `docs/`. Open `docs/_build/html/index.html`
in your browser. To rebuild it (venv activated):
```
cd docs
.\make.bat html      # Windows
make html            # macOS or Linux
```

## Running the tests
```
python manage.py test
```

The tests create a temporary database called `test_information_station`.
Run them with the venv setup; the Docker database user has no access to it.

## Design decisions
- Independent articles (no publisher) are published immediately
- Publishers are created by registering a Publisher account, not in the admin
- Editors register themselves but have no access until a publisher adds them
- A publisher adds existing editor and journalist accounts by username
- An editor belongs to one publisher; a journalist can write for several
- The admin panel is for maintenance only
- Many-to-many fields are cleared for the wrong role, not set to None
- A journalist's edit sends a publisher article back for approval
- Other people's articles return 404, not 403
- Only readers can subscribe

## Known limitations
- Re-approving an edited article emails subscribers again
- Clearing the publisher on a pending article makes it independent
- Removing a journalist or editor from a publisher keeps their existing articles
- A publisher can add any journalist account by username without asking them first
