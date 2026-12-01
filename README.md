# Information Station

A Django news platform where journalists publish articles, editors approve
them, and readers subscribe to specific journalists and/or publications 
and approved articles are mailed emailed to them.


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
git clone https://github.com/garethhalk94-jpg/information_station.git
cd information_station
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
DB_USER=root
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

### 1. Log in at /admin/ with your administrator account.
### 2. Create a Publisher, then add journalists and editors to it.
   (Register the users first; editors are promoted with the
   "Make selected users editors" action.)
### 3. Journalists can now publish under that publisher, and its editors
   can review and approve those articles.

`createsuperuser` makes an account with a Reader role, so a seperate
Editor account is needed to try the review queue.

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
