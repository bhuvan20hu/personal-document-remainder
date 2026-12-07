Personal Document Reminder System

A web-based application developed using Django to help users manage their personal documents and keep track of document expiry dates.

Features

- User Registration and Login
- Personal Document Management
- Add, Edit and Delete Documents
- Document Expiry Date Tracking
- Email Expiry Reminders
- Dashboard for Document Overview
- Renewal History
- User Profile and Settings
- Password Reset

Technologies Used

- Frontend: HTML, CSS, JavaScript
- Backend: Python, Django
- Database: SQLite
- API: Django REST Framework

Installation and Setup

1. Clone the repository:
   
   "git clone https://github.com/bhuvan20hu/personal-document-remainder.git"

2. Navigate to the project folder:
   
   "cd personal-document-remainder"

3. Create a virtual environment:
   
   "python -m venv venv"

4. Activate the virtual environment:
   
   "venv\Scripts\activate"

5. Install the required packages:
   
   "pip install -r requirements.txt"

6. Configure your environment variables using ".env.example".

7. Run database migrations:
   
   "python manage.py migrate"

8. Start the development server:
   
   "python manage.py runserver"

## Project Access

This project currently runs locally using Django.

Local URL:
http://127.0.0.1:8000/

Note:
The application is not deployed yet.
To access the application, run the Django development server locally.

Project Structure

- "accounts/" – User account management
- "api/" – API functionality
- "config/" – Project configuration
- "documents/" – Document management functionality
- "static/" – CSS, JavaScript and static files
- "templates/" – HTML templates
- "manage.py" – Django management utility

Purpose

The main purpose of this project is to help users organize their important personal documents and receive timely reminders before their documents expire.
