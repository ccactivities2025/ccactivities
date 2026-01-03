# PMC Learners Profile Tracker

A comprehensive student activity management system built with Flask and Supabase.

## Features

### For Students
- **Data Entry**: Submit activities with evidence (links, files)
- **Profile Management**: View and update personal profile

### For Admins
- **Dashboard**: Overview with statistics and charts
- **Student Management**: Add, import, view, delete students
- **Activity Verification**: Review and approve/reject submissions
- **Criteria Management**: Define evaluation criteria
- **User Management**: Create admin/student accounts
- **Reports**: Export data for analysis

## Tech Stack

- **Backend**: Python Flask
- **Database**: Supabase (PostgreSQL)
- **Frontend**: Tailwind CSS, Chart.js
- **Icons**: Font Awesome

## Setup Instructions

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Supabase

1. Create a new project at [supabase.com](https://supabase.com)
2. Go to SQL Editor and run the schema from `database/schema.sql`
3. Copy your project URL and anon key from Settings > API

### 3. Configure Environment

Edit the `.env` file with your Supabase credentials:

```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key
SECRET_KEY=your-secret-key-change-this
```

### 4. Run the Application

```bash
python app.py
```

The app will be available at `http://localhost:5000`

## Default Login

After running the database schema, you can login with:
- **Email**: admin@pmc.edu
- **Password**: admin123

⚠️ **Change this password immediately in production!**

## Project Structure

```
Student Activity/
├── app.py                 # Main Flask application
├── requirements.txt       # Python dependencies
├── .env                   # Environment variables
├── database/
│   └── schema.sql        # Supabase database schema
├── static/
│   └── uploads/          # File uploads directory
└── templates/
    ├── base.html         # Base template with sidebar
    ├── login.html        # Login page
    ├── dashboard.html    # Admin dashboard
    ├── data_entry.html   # Activity submission form
    ├── students.html     # Students list
    ├── add_student.html  # Add student form
    ├── import_students.html  # CSV import
    ├── student_detail.html   # Student profile
    ├── criteria.html     # Criteria list
    ├── add_criteria.html # Add criteria form
    ├── activities.html   # Activities management
    ├── users.html        # User management
    ├── add_user.html     # Add user form
    ├── reports.html      # Reports page
    ├── profile.html      # User profile
    ├── 404.html          # Error page
    └── 500.html          # Error page
```

## User Roles

| Role | Permissions |
|------|------------|
| **Admin** | Full access to all features |
| **Coordinator** | Manage students, verify activities |
| **Student** | Submit activities only |

## PMC Criteria

The system comes with predefined criteria:

1. **PMC1**: Academic Excellence
2. **PMC2**: Sports & Games
3. **PMC3**: Cultural Activities
4. **PMC4**: Community Service
5. **PMC5**: Technical Skills
6. **PMC6**: Leadership
7. **PMC7**: Innovation & Research

## Screenshots

### Login Page
Modern gradient design with secure authentication.

### Dashboard
Interactive charts showing department completion rates and activity status.

### Data Entry
Clean form for submitting activities with file upload support.

## License

MIT License - Feel free to use and modify.

## Support

For issues and feature requests, please create an issue in the repository.
