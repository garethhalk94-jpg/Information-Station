# Information Station

A Django news platform where journalists publish articles, editors approve
them, and readers subscribe to specific journalists and/or publications 
and approved articles are emailed to them.


# Planning

All planning can be found in the Planning folder in the root directory.


# Features

- Register as either a Reader or a Journalist
- Log in as a Reader, Journalist or Editor
- Reader: browse, subscribe to publishers and journalists, subscribed articles via the API
- Journalist: write, edit and delete own articles and newsletters
- Editor: review queue, approve, edit and delete any article or newsletter under their publication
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


# Setup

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
```

Keep the single quotes around the secret key, and no spaces around `=`.


## 6. Create the tables
```
python manage.py migrate
```

No other set-up is needed. The **Readers**, **Journalists** and **Editors**
groups are created automatically the first time someone registers.

## 7. Create an administrator
Editors can only be added in the administration panel, `127.0.0.1:8000/admin/`.
You will need an administrator to register the Editors and assign them to 
their Publication.

```
python manage.py createsuperuser
```
... and follow the prompts.

## 8. Start the site
```
python manage.py runserver
```

Open http://127.0.0.1:8000/ in your browser. Stop the server with `Ctrl+C` in the terminal.

## First-time set-up in the admin

1. Log in at `/admin/` with your administrator account.
2. Create a **Publisher**.
3. Register the journalists and editors on the site first (journalists
   through the Register page; editors as ordinary accounts), then:
   - Open the Publisher and add its **journalists**. A journalist can only
     publish under a publisher they have been added to.
   - Open **Users**, select the editor accounts and run the
     "Make selected users editors" action.
   - Open each editor's user page and choose their **Editor publisher**,
     then save. An editor belongs to one publisher only and sees only that
     publisher's articles. Without this, their Review Queue is empty.

`createsuperuser` makes an account with a Reader role, so a separate
Editor account is needed to try the review queue.

## Environment variables
Copy `.env.example` to `.env` and fill in these values:

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Django's secret key (generated in step 5) |
| `DB_NAME` | MariaDB database name (`information_station`) |
| `DB_USER` | MariaDB user created in step 4 |
| `DB_PASSWORD` | Password for that user |
| `DB_HOST` | Database host (`127.0.0.1`) |
| `DB_PORT` | Database port (`3306`) |
| `APPROVED_API_KEY` | Shared key sent in the `X-API-Key` header when an approved article is logged to `/api/approved/` |

## Roles and permissions
| Role | View | Add | Change | Delete |
|---|---|---|---|---|
| Reader | Articles, Newsletters | – | – | – |
| Journalist | Articles, Newsletters | Articles, Newsletters | Own | Own |
| Editor | Articles, Newsletters | Newsletters | Articles of their publisher, Newsletters | Articles of their publisher, Newsletters |

Each role has a group (Readers, Journalists, Editors). A user's group is set
from their role every time they are saved. Editors are created by an
administrator (see "First-time set-up in the admin").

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

## Running the tests
```
python manage.py test
```

The tests create a temporary database called `test_information_station`
for testing

## Design decisions
- Independent articles (no publisher) are published immediately
- Editors are created by an administrator, not through registration
- Many-to-many fields are cleared for the wrong role, not set to None
- A journalist's edit sends a publisher article back for approval
- Other people's articles return 404, not 403
- Only readers can subscribe

## Known limitations
- Re-approving an edited article emails subscribers again
- Clearing the publisher on a pending article makes it independent
