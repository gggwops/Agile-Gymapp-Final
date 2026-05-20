# GymPro — Gym Management System

A comprehensive web-based gym management system built with Flask, featuring member management, membership billing, class scheduling, and trainer assignment with hour tracking across four development sprints.

---

## 📋 Requirements

### System Requirements

- **Python**: 3.8 or higher

### Python Dependencies

- Flask >= 3.0.0
- Werkzeug (for password hashing and security)
- SQLite3 (built-in with Python)

---

## Install Dependencies

```bash
pip install -r requirements.txt
```

---

## ▶️ How to Run

### Option 1: Direct Python Execution

```bash
python app.py
```

### Option 2: Flask CLI

```bash
flask run
```

### After Starting

1. Open your browser and navigate to:
   ```
   http://127.0.0.1:5000
   ```
2. The application will initialize the database and seed default data on first run.

---

## 🔐 Test Credentials

### Admin Account (Full System Access)

- **Email**: `admin@gym.com`
- **Password**: `Admin@123`

### Manager Account (Trainer & Trainer Hours Management)

- **Email**: `manager@gym.com`
- **Password**: `Manager@123`

### Regular Member Account

- **Email**: Register a new account via the website
- **Password**: Must be 8+ characters with uppercase, lowercase, and a number

---

## 📁 Project Structure

```
agile project/
├── app.py                    # Main Flask application
├── requirements.txt          # Python dependencies
├── gym.db                    # SQLite database (auto-created)
├── gym_members.csv          # Optional: CSV import for members
├── gym_membership.csv       # Optional: CSV import for memberships
├── templates/
│   ├── index.html           # Main UI template (all pages)
│   └── MAIN.html            # Compatibility redirect
└── static/
    └── styles.css           # CSS styles (optional alternate stylesheet)
```

---

## 🎯 Features by Module

### Sprint 1: Member Management

- User registration and login
- Member profile management
- Admin controls for member management
- Password security with validation

### Sprint 2: Membership Plans & Billing

- Create and manage membership plans
- Member subscription system
- Billing history tracking
- Multiple payment method support

### Sprint 3: Class & Activity Scheduling

- Create and schedule gym classes
- Member class registration
- Capacity management
- Trainer assignment to classes

### Sprint 4: Trainer Assignment & Hour Tracking

- Trainer profile management
- Class assignment scheduling
- Working hours tracking
- Trainer availability and conflict detection
- Hour reporting and exports

---

## 🔄 Database

The application uses **SQLite** for data persistence:

- **File**: `gym.db` (auto-created in the project root)
- **Tables**: Members, Membership Plans, Classes, Trainers, Working Hours, and more
- **Automatic Initialization**: First run creates all tables and seeds default data

### Seeded Data Includes:

- 1 Admin account
- 1 Manager account
- 10 Pre-configured trainers with specializations
- 6 Sample gym classes
- 4 Membership plans (Basic, Standard, Premium, Annual)

---

## 🌐 Website Navigation

### For Members

- **Dashboard**: Overview of available classes
- **Members**: Login/Register and profile management
- **Plans & Billing**: Browse and subscribe to membership plans
- **Classes**: View and register for gym classes

### For Admins/Managers

- **Dashboard**: System statistics and trainer assignments
- **Members**: Full member database and management
- **Classes**: Create and manage classes
- **Trainers**: Manage trainer profiles
- **Add Trainer**: Register new trainers
- **Working Hours**: Track and review trainer hours

---

## 📝 Common Tasks

### Add a New Member

1. Go to the **Members** page (unauthenticated)
2. Click **CREATE ACCOUNT**
3. Fill in all required fields and submit
4. Login with your new credentials

### Create a Membership Plan (Admin Only)

1. Login as admin
2. Navigate to **Plans & Billing**
3. Scroll to "Add New Plan"
4. Enter plan details and submit

### Schedule a Class (Admin/Manager)

1. Navigate to **Classes**
2. Fill out "Add New Class" form
3. Select a trainer and schedule day/time
4. Submit to create the class

### Assign Trainer to Class (Admin/Manager)

1. Navigate to **Trainers**
2. Use the assignment form
3. Select trainer, class, date, and time
4. Hours are automatically calculated and recorded

### Track Trainer Hours (Admin Only)

1. Navigate to **Working Hours**
2. Add manual hour entries or view auto-recorded hours
3. Export trainer report as CSV

---

## ⚙️ Configuration

### Database Path

- Default: `./gym.db` in the project root
- To change: Modify `DB_PATH` in `app.py`

### Server Settings

- **Default Port**: 5000
- **Default Host**: 127.0.0.1 (localhost)
- **Debug Mode**: Enabled by default

To modify server settings, edit the last lines of `app.py`:

```python
app.run(debug=True, port=5000)
```

---

## 🐛 Troubleshooting

### Port 5000 Already in Use

```bash
# Kill the process on Windows:
netstat -ano | findstr :5000
taskkill /PID <PID> /F

# Or run on a different port:
# Edit the last line of app.py and change port to 5001
```

### Database Errors

```bash
# Delete the existing database to reset:
rm gym.db

# Restart the application (will recreate the database)
python app.py
```

### Dependencies Not Installing

```bash
# Upgrade pip first:
python -m pip install --upgrade pip

# Then install requirements:
pip install -r requirements.txt
```

---

## 📞 Support

For issues or questions about the GymPro system:

1. Check the troubleshooting section above
2. Verify all dependencies are installed: `pip list`
3. Ensure Python 3.8+ is being used: `python --version`
4. Verify the database exists: Check for `gym.db` file in project root

---

## 📄 License

GymPro is a demonstration project built for educational purposes.

---

**Last Updated**: May 20, 2026  
**Version**: 4.0
