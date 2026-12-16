# presaNews

## An Example Project to Simulate a Newsletter Website

Newsletter task project for school. Users can register as a Reader, Editor, or Journalist. Journalists can create, edit, and delete articles and newsletters. Editors can edit, delete, and approve articles and newsletters. Readers can view approved articles and newsletters and subscribe to publishers or journalists.

## Installation

1. Clone the repository (or download the ZIP and extract):
   ```bash
   git clone https://github.com/matthewcflatland/presaNews.git
   ```

2. Create and activate a virtual environment (recommended):
   ```bash
   cd presaNews
   ```
   On Windows:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```
   On macOS/Linux:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. Install the required Python packages:
   ```bash
   pip install -r requirements.txt
   ```

4. Create a `.env` file in the root directory and enter the `SECRET_KEY` (use `.env.example` for reference).

5. Configure Email Settings: For sending emails (such as password resets), add your email credentials to the `.env` file in the root directory:
   ```env
   EMAIL_HOST_USER=your-email@example.com
   EMAIL_HOST_PASSWORD=your-email-password-or-app-password
   ```
   *(Note: For Gmail, use an App Password rather than your regular account password.)*

## Database Setup

This project's task specifies **MariaDB** (compatible with Django's `django.db.backends.mysql` backend and MySQL/MariaDB client libraries):

1. Create the MariaDB/MySQL database: Log into your MariaDB or MySQL server and create the database:
   ```sql
   CREATE DATABASE presanews_db;
   ```

2. Update database settings in `presaNews/settings.py` if needed:
   ```python
   DATABASES = {
       'default': {
           'ENGINE': 'django.db.backends.mysql',
           'NAME': 'presanews_db',
           'HOST': 'localhost',
           'PORT': '',
       }
   }
   ```

3. Update the `.env` file in the root directory with your database credentials (for example, `DB_USER` and `DB_PASSWORD`).

4. Install the MySQL/MariaDB Python adapter if not already installed:
   ```bash
   pip install mysqlclient
   ```

5. Apply migrations to create the database tables:
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

6. Create a superuser (for admin access):
   ```bash
   python manage.py createsuperuser
   ```
   Follow the prompts to create an account with admin privileges.

## Usage

Run the development server:
```bash
python manage.py runserver
```

Access the application in your browser at `http://127.0.0.1:8000/`. You can log in, register new users, create and manage articles and newsletters, and test password reset functionality.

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

Run the Django test suite from the project root with your virtual environment activated:
```bash
python manage.py test
```

To run tests for a specific app or test module:
```bash
python manage.py test grabsomore
python manage.py test newsletter
```

## Password Reset Testing

If you want to test password reset functionality without sending real emails:

1. Set the email backend in `presaNews/settings.py` (or via environment configuration) to the console backend:
   ```python
   EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
   ```
2. Submit a password reset request in the app and check your terminal/console output for the generated reset link.
3. Copy and paste the link into your browser to complete the password reset.

## Troubleshooting

* **MySQL/MariaDB Client Missing Error:** If you see `ModuleNotFoundError: No module named 'mysqlclient'`, install it with:
  ```bash
  pip install mysqlclient
  ```
* **SMTP Authentication Error:** Verify your `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD` values in `.env`, and use an App Password if your email provider requires one.
* **Static Files Not Loading:** During development, Django serves static files automatically when configured properly; for production, configure `STATIC_ROOT` and run `python manage.py collectstatic`.