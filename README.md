# 

# presaNews

## A Example project to simulate a newsletter website

Newsletter task project for school. Can register as a Reader, Editor, or Journalist. Journalist can create, edit, delete articles and newsletters. Editors can edit, delete, and approve articles and newsletters. Readers can view approved articles and newsletters and subscribe to publishers or journalists.

## Installation

1. Clone the repository(or download the ZIP and extract): git clone https://github.com/matthewcflatland/presaNews.git

2. Create and activate a virtual environment (recommended):

&emsp;&emsp;```cd presaNews```

&emsp;&emsp;On Windows:  
&emsp;&emsp;&emsp;```python -m venv venv```  
&emsp;&emsp;&emsp;```venv\Scripts\activate```  

&emsp;&emsp;On macOS/Linux:  
&emsp;&emsp;&emsp;```python3 -m venv venv```  
&emsp;&emsp;&emsp;```source venv/bin/activate```  

2. Install the required Python packages:  
&emsp;&emsp;```pip install -r requirements.txt```
3. Create an .env file in the root directory and enter the SECRET\_KEY=’secret-key-from-setting.py’. Use the .env.example for reference.
4. Configure Email Settings: For sending emails (like password resets), update your email credentials in .env file in root directory. EMAIL\_HOST\_USER = 'your-email@example.com' EMAIL\_HOST\_PASSWORD = 'your-email-password-or-app-password' Note: For Gmail, you might need to create an App Password and enable "Less secure app access".

## Database Setup

1. Create MySQL database: Login to your MySQL server and create the database:  
&emsp;&emsp;```CREATE DATABASE presanews\_db;```
2. Update database settings in presaNews/settings.py if your MySQL username or password differ: DATABASES = { 'default': { 'ENGINE': 'django.db.backends.mysql', 'NAME': 'presanews\_db', 'HOST': 'localhost', 'PORT': '', } }
3. Update .env file in root directory with database credentials: 'DB\_USER': 'root', 'DB\_PASSWORD': 'your\_mysql\_password',
4. Install MySQL Python adapter if not already installed:  
&emsp;&emsp;```pip install mysqlclient```
5. Apply migrations: Run the following commands to create the necessary database tables:  
&emsp;&emsp;```python manage.py makemigrations```  
&emsp;&emsp;```python manage.py migrate```
6. Create a superuser (for admin access): ```python manage.py createsuperuser``` Follow the prompts to create a user with admin privileges.

## Usage

Run the development server: ```python manage.py runserver```  
Access the application: Open your browser and go to: http://127.0.0.1:8000/ You can login, register new users, create articles and newsletters, and test password reset functionality.

Authentication (grabsomore app): Login at / (root URL) Register at /register/ Request password reset at /request-password-reset/ Reset password via emailed token link presaNews (presaNews app): View all Articles and Newsletters at / (root URL, depending on project URL setup) View Articles. Edit Articles(if authorized), add articles, delete articles. View Newsletters(if authorized), add newsletters, delete newsletters, edit newsletters.

## API Endpoints

* ```GET /api/articles/```: Return a list of all approved articles.

* ```GET /api/articles/subscribed/```: Return articles only from the

&emsp;reader’s subscribed publishers/journalists.

* ```GET /api/articles/\<id\>/```: Retrieve a single article.

* ```POST /api/articles/```: Create article (journalists only).

* ```PUT /api/articles/\<id\>/```: Update article (editors/journalists).

* ```DELETE /api/articles/\<id\>/```: Delete article (editors/journalists).

All API endpoints require authentication. Use ```POST /api/token/``` with login credentials to receive your login token. Header needs to contain: ```Authorization: Token ‘user-login-token’```

## Password Reset Testing

If you want to test password reset functionality without sending real emails:

1. Change email backend in presaNews/settings.py to console: EMAIL\_BACKEND = "django.core.mail.backends.console.EmailBackend"
2. When you submit a password reset request, the reset link will print in your console/terminal.
3. Copy and paste the link into your browser to reset the password.

## Troubleshooting

MySQL Client Missing Error: If you get ModuleNotFoundError: No module named 'mysqlclient', install it with: pip install mysqlclient SMTP Authentication Error: Make sure you use correct email and password. For Gmail, you might need to use App Passwords instead of your regular password. Static files not loading: During development, Django serves static files automatically. For production, you need to configure static files properly.
