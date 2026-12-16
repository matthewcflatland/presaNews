# presaNews

## An Example Project to Simulate a Newsletter Website

Newsletter task project for school. Users can register as a Reader, Editor, or Journalist. Journalists can create, edit, and delete articles and newsletters. Editors can edit, delete, and approve articles and newsletters. Readers can view approved articles and newsletters and subscribe to publishers or journalists.

## Environment Variables (`.env`)

Create a `.env` file in the project root (see `.env.example` if present) with your Django secret key, database credentials, and email settings:

```env
SECRET_KEY=your-secret-key
DB_USER=presanews_user
DB_PASSWORD=your-database-password
MARIADB_ROOT_PASSWORD=your-root-password
EMAIL_HOST_USER=your-email@example.com
EMAIL_HOST_PASSWORD=your-email-password-or-app-password
```

*(Note: For Gmail, use an App Password rather than your regular account password.)*

---

## Option 1: Build and Run With `venv` (Local Python)

1. Clone the repository:
   ```bash
   git clone https://github.com/matthewcflatland/presaNews.git
   cd presaNews
   ```

2. Create and activate a virtual environment:
   * **Windows:**
     ```bash
     python -m venv venv
     venv\Scripts\activate
     ```
   * **macOS/Linux:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. Upgrade `pip` and install dependencies (including `mysqlclient` for MariaDB):
   ```bash
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. Create the MariaDB database (`presanews_db`) on your server:
   ```sql
   CREATE DATABASE presanews_db;
   ```

5. Apply database migrations and create an admin superuser:
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   python manage.py createsuperuser
   ```

6. Start the development server:
   ```bash
   python manage.py runserver
   ```

---

## Option 2: Build and Run With Docker

### Path A: Run Both `web` and MariaDB in Docker Compose

1. Ensure `docker-compose.yml` defines both the `db` (MariaDB) and `web` services, and that `settings.py` reads `DB_HOST` (defaulting to `localhost` outside Docker, or `db` inside Compose):
   ```python
   DATABASES = {
       "default": {
           "ENGINE": "django.db.backends.mysql",
           "NAME": "presanews_db",
           "USER": os.getenv("DB_USER"),
           "PASSWORD": os.getenv("DB_PASSWORD"),
           "HOST": os.getenv("DB_HOST", "localhost"),
           "PORT": "3306",
       }
   }
   ```

2. Build the Docker images:
   ```bash
   docker compose build
   ```

3. Start the MariaDB service and wait until it is healthy:
   ```bash
   docker compose up -d db
   docker compose ps
   ```

4. Run database migrations and (optionally) create a superuser inside the `web` container:
   ```bash
   docker compose run --rm web python manage.py migrate
   docker compose run --rm web python manage.py createsuperuser
   ```

5. Start the Django development server in Docker:
   ```bash
   docker compose up web
   ```

### Path B: Run `web` in Docker and Connect to MariaDB on Your Host Machine

If MariaDB is already installed and running directly on your host machine:

1. Configure your host MariaDB server to listen on network interfaces (`bind-address = 0.0.0.0` in `my.ini` if needed, followed by restarting the MariaDB service), allow your `DB_USER` account to connect from Docker (`'%'` or Docker gateway IP), and allow TCP port `3306` through your firewall.
2. In `docker-compose.yml`, point the `web` service's `DB_HOST` to `host.docker.internal` (with `extra_hosts: ["host.docker.internal:host-gateway"]` if needed).
3. Build and start the container, then run migrations:
   ```bash
   docker compose build
   docker compose up -d
   docker compose exec web python manage.py migrate
   ```

---

## Usage

Access the application in your browser at `http://127.0.0.1:8000/` (or `http://localhost:8000/`). You can log in, register new users, create and manage articles and newsletters, and test password reset functionality.

* **Authentication (`grabsomore` app):** Log in at `/` (or the configured login route), register at `/register/`, request a password reset at `/request-password-reset/`, and reset your password via the emailed token link.
* **Newsletter (`newsletter` app):** View articles and newsletters, create/edit/delete/approve content according to role permissions, and manage subscriptions or publishers.

## API Endpoints

* `POST /api/token/`: Obtain an authentication token using login credentials.
* `GET /api/articles/`: Return a list of all approved articles.
* `GET /api/articles/subscribed/`: Return articles only from the reader's subscribed publishers or journalists.
* `GET /api/articles/<id>/`: Retrieve a single article.
* `POST /api/articles/`: Create an article (journalists only).
* `PUT /api/articles/<id>/`: Update an article (editors/journalists).
* `DELETE /api/articles/<id>/`: Delete an article (editors/journalists).

All protected API endpoints require authentication. Obtain a token via `POST /api/token/` and include it in the request header:

```text
Authorization: Token <user-login-token>
```

## Running Tests

With your virtual environment activated:

```bash
python manage.py test
python manage.py test grabsomore
python manage.py test newsletter
```

Or inside Docker Compose:

```bash
docker compose exec web python manage.py test
```

## Password Reset Testing

If you want to test password reset functionality without sending real emails:

1. Set the email backend in `settings.py` (or via environment configuration) to the console backend:
   ```python
   EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
   ```
2. Submit a password reset request in the app and check your terminal/console output for the generated reset link.
3. Copy and paste the link into your browser to complete the password reset.

## Troubleshooting

* **Docker `pip install` Build Errors for `mysqlclient`:** Ensure your `Dockerfile` installs system build/client packages (such as `build-essential`, `pkg-config`, and `libmariadb-dev` on Debian/Ubuntu-based Python images) before `pip install -r requirements.txt`.
* **Docker Cannot Reach Host MariaDB:** Verify `DB_HOST` is set to `host.docker.internal` (rather than `localhost`), the database user has host privileges from Docker, and port `3306` is open in your firewall.
* **SMTP Authentication Error:** Verify your `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD` values in `.env`, and use an App Password if your email provider requires one.
* **Static Files Not Loading:** During development, Django serves static files automatically when configured properly; for production, configure `STATIC_ROOT` and run `python manage.py collectstatic`.