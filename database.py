import sqlite3
import hashlib
import pandas as pd
from datetime import datetime

DB_NAME = 'leave_management.db'

def dict_factory(cursor, row):
    """Helper to return SQLite results as dictionaries instead of tuples."""
    d = {}
    for idx, col in enumerate(cursor.description):
        d[col[0]] = row[idx]
    return d

def create_connection():
    """Create a database connection."""
    conn = None
    try:
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = dict_factory  # Use dict_factory for better data handling
        return conn
    except sqlite3.Error as e:
        print(f"Error connecting to database: {e}")
    return conn

def create_tables():
    """Creates all necessary tables and inserts initial data."""
    conn = create_connection()
    if conn is not None:
        try:
            cursor = conn.cursor()
            
            # 1. USERS Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS USERS (
                    id INTEGER PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL,
                    role TEXT NOT NULL, -- 'Employee', 'Manager', 'HR'
                    manager_id INTEGER,
                    leave_balance REAL DEFAULT 20.0,
                    FOREIGN KEY (manager_id) REFERENCES USERS (id)
                )
            """)
            
            # 2. LEAVE_TYPES Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS LEAVE_TYPES (
                    id INTEGER PRIMARY KEY,
                    name TEXT UNIQUE NOT NULL
                )
            """)
            
            # 3. LEAVE_REQUESTS Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS LEAVE_REQUESTS (
                    id INTEGER PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    leave_type_name TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    days_requested REAL NOT NULL,
                    reason TEXT,
                    status TEXT DEFAULT 'Pending', -- 'Pending', 'Approved', 'Rejected'
                    applied_on TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES USERS (id)
                )
            """)
            
            # --- Initial Data Insertion ---
            
            # Leave Types
            default_types = [('Vacation',), ('Sick Leave',), ('Casual Leave',)]
            cursor.executemany("INSERT OR IGNORE INTO LEAVE_TYPES (name) VALUES (?)", default_types)

            # Test Users
            hashed_pass = hashlib.sha256("password".encode()).hexdigest()
            users_data = [
                ('hr_admin', hashed_pass, 'HR', None, 30.0),
                ('manager_a', hashed_pass, 'Manager', 1, 25.0), # Reports to HR
                ('employee_1', hashed_pass, 'Employee', 2, 20.0), # Reports to Manager A
            ]
            
            # Ensure the HR user (id 1) exists before adding managers/employees
            for i, (username, pwd, role, manager_id, balance) in enumerate(users_data, 1):
                # Use a specific ID for initial users for consistency
                cursor.execute("INSERT OR IGNORE INTO USERS (id, username, password, role, manager_id, leave_balance) VALUES (?, ?, ?, ?, ?, ?)", 
                               (i, username, pwd, role, manager_id, balance))
            
            conn.commit()
            print("Database setup complete with initial users.")
        except sqlite3.Error as e:
            print(f"Error during database initialization: {e}")
        finally:
            conn.close()

# --- User & Login Functions ---

def get_user(username):
    """Fetch a user by username for login verification."""
    conn = create_connection()
    if conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM USERS WHERE username = ?", (username,))
        user_data = cursor.fetchone()
        conn.close()
        return user_data

# --- Leave Type Functions ---

def get_leave_types():
    """Fetch all available leave types."""
    conn = create_connection()
    if conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM LEAVE_TYPES")
        data = cursor.fetchall()
        conn.close()
        return data

# --- Leave Request Functions ---

def add_leave_request(user_id, leave_type_name, start_date, end_date, days_requested, reason):
    """Inserts a new leave request into the database."""
    conn = create_connection()
    if conn:
        try:
            cursor = conn.cursor()
            applied_on = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute(
                """INSERT INTO LEAVE_REQUESTS (user_id, leave_type_name, start_date, end_date, days_requested, reason, applied_on) 
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (user_id, leave_type_name, start_date, end_date, days_requested, reason, applied_on)
            )
            conn.commit()
        except sqlite3.Error as e:
            print(f"Error adding request: {e}")
        finally:
            conn.close()

def get_leave_history(user_id):
    """Fetches all leave requests for a specific employee."""
    conn = create_connection()
    if conn:
        query = "SELECT start_date, end_date, leave_type_name, days_requested, status, reason FROM LEAVE_REQUESTS WHERE user_id = ? ORDER BY applied_on DESC"
        history_df = pd.read_sql_query(query, conn, params=(user_id,))
        conn.close()
        return history_df
    return pd.DataFrame()

def get_pending_requests(manager_id):
    """Fetches pending requests for employees reporting to the given manager."""
    conn = create_connection()
    if conn:
        query = """
            SELECT r.id, r.user_id, u.username, r.leave_type_name, r.start_date, r.end_date, r.days_requested, r.reason
            FROM LEAVE_REQUESTS r
            JOIN USERS u ON r.user_id = u.id
            WHERE u.manager_id = ? AND r.status = 'Pending'
            ORDER BY r.applied_on ASC
        """
        pending_df = pd.read_sql_query(query, conn, params=(manager_id,))
        conn.close()
        return pending_df
    return pd.DataFrame()

def update_leave_status(request_id, status, user_id, days_requested):
    """Updates the request status and the user's leave balance if approved."""
    conn = create_connection()
    if conn:
        try:
            cursor = conn.cursor()
            
            # 1. Update the request status
            cursor.execute("UPDATE LEAVE_REQUESTS SET status = ? WHERE id = ?", (status, request_id))
            
            # 2. Update leave balance if approved
            if status == 'Approved':
                cursor.execute("UPDATE USERS SET leave_balance = leave_balance - ? WHERE id = ?", 
                               (days_requested, user_id))
            
            conn.commit()
        except sqlite3.Error as e:
            print(f"Error updating status: {e}")
        finally:
            conn.close()

def get_managed_employees_history(manager_id):
    """Fetches approved/rejected history for employees reporting to the manager."""
    conn = create_connection()
    if conn:
        query = """
            SELECT u.username, r.start_date, r.end_date, r.leave_type_name, r.days_requested, r.status
            FROM LEAVE_REQUESTS r
            JOIN USERS u ON r.user_id = u.id
            WHERE u.manager_id = ? AND r.status != 'Pending'
            ORDER BY r.applied_on DESC
        """
        history_df = pd.read_sql_query(query, conn, params=(manager_id,))
        conn.close()
        return history_df
    return pd.DataFrame()

def get_all_leave_requests():
    """HR function to get all requests."""
    conn = create_connection()
    if conn:
        query = """
            SELECT u.username, r.start_date, r.end_date, r.leave_type_name, r.days_requested, r.status, r.applied_on
            FROM LEAVE_REQUESTS r
            JOIN USERS u ON r.user_id = u.id
            ORDER BY r.applied_on DESC
        """
        all_df = pd.read_sql_query(query, conn)
        conn.close()
        return all_df
    return pd.DataFrame()

# Initialize the database and tables on import
create_tables()