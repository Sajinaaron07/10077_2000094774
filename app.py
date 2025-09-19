import sqlite3
import os
import sys
import requests
import json
from flask import Flask, render_template, request, redirect, url_for, session, flash, g, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
from datetime import datetime

# Environment variables with secure defaults for demo
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'hexaware_admin_2025')
ADMIN_EMPLOYEE_ID = os.environ.get('ADMIN_EMPLOYEE_ID', 'EMP001').upper()
SESSION_SECRET = os.environ.get('SESSION_SECRET', 'hexaride_secure_session_2025')

# Warn if using demo defaults (for production awareness)
if not os.environ.get('SESSION_SECRET'):
    print("WARNING: Using demo session secret. Set SESSION_SECRET environment variable for production.", file=sys.stderr)
if not os.environ.get('ADMIN_PASSWORD'):
    print("WARNING: Using demo admin password. Set ADMIN_PASSWORD environment variable for production.", file=sys.stderr)

app = Flask(__name__)
app.secret_key = SESSION_SECRET

# Initialize SocketIO for real-time notifications
socketio = SocketIO(app, cors_allowed_origins=[])

# Configure secure session cookies
app.config.update(
    SESSION_COOKIE_SECURE=False,  # Set to True for HTTPS in production
    SESSION_COOKIE_HTTPONLY=True,  # Prevent XSS attacks
    SESSION_COOKIE_SAMESITE='Lax',  # CSRF protection
    PERMANENT_SESSION_LIFETIME=3600  # 1 hour session timeout
)

DATABASE = 'ridepool.db'

def get_db():
    """Get database connection"""
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_db(exception):
    """Close database connection"""
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    """Initialize database with required tables"""
    with app.app_context():
        db = get_db()
        # Create base tables
        db.executescript('''
            CREATE TABLE IF NOT EXISTS users (
                employee_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                password TEXT,
                role TEXT DEFAULT 'both'
            );
            
            CREATE TABLE IF NOT EXISTS journeys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                driver_id TEXT NOT NULL,
                route_from TEXT NOT NULL,
                route_to TEXT NOT NULL,
                pickup_location TEXT,
                destination_location TEXT,
                departure_time TEXT NOT NULL,
                available_seats INTEGER NOT NULL,
                cost_method TEXT NOT NULL,
                cost_amount REAL DEFAULT 0,
                fare_per_person REAL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'active',
                FOREIGN KEY (driver_id) REFERENCES users (employee_id)
            );
            
            CREATE TABLE IF NOT EXISTS ride_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                journey_id INTEGER NOT NULL,
                rider_id TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                requested_at TEXT DEFAULT CURRENT_TIMESTAMP,
                responded_at TEXT,
                FOREIGN KEY (journey_id) REFERENCES journeys (id),
                FOREIGN KEY (rider_id) REFERENCES users (employee_id)
            );
            
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                type TEXT NOT NULL,
                related_id INTEGER,
                is_read BOOLEAN DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (employee_id)
            );
        ''')
        
        # Add password column if it doesn't exist
        try:
            db.execute('ALTER TABLE users ADD COLUMN password TEXT')
        except:
            pass  # Column already exists
        
        # Add is_admin column if it doesn't exist
        try:
            db.execute('ALTER TABLE users ADD COLUMN is_admin BOOLEAN DEFAULT 0')
        except:
            pass  # Column already exists
        
        # Add enhanced location columns if they don't exist
        try:
            db.execute('ALTER TABLE journeys ADD COLUMN pickup_location TEXT')
        except:
            pass
        try:
            db.execute('ALTER TABLE journeys ADD COLUMN destination_location TEXT')
        except:
            pass
        try:
            db.execute('ALTER TABLE journeys ADD COLUMN fare_per_person REAL DEFAULT 0')
        except:
            pass
        
        # Insert or update users with passwords and admin status
        db.executescript('''
            INSERT OR REPLACE INTO users (employee_id, name, email, phone, password, is_admin) VALUES
            ('EMP001', 'Alice Johnson', 'alice.johnson@company.com', '+1-555-0101', 'alice123', 1),
            ('EMP002', 'Bob Smith', 'bob.smith@company.com', '+1-555-0102', 'bob123', 0),
            ('EMP003', 'Carol Davis', 'carol.davis@company.com', '+1-555-0103', 'carol123', 0),
            ('EMP004', 'David Wilson', 'david.wilson@company.com', '+1-555-0104', 'david123', 0),
            ('EMP005', 'Emma Brown', 'emma.brown@company.com', '+1-555-0105', 'emma123', 0);
        ''')
        db.commit()

@app.route('/')
def index():
    """Home page - redirect to login if not authenticated"""
    if 'user_id' in session:
        role = session.get('role')
        if role == 'driver':
            return redirect(url_for('driver_dashboard'))
        elif role == 'admin':
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('rider_dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if request.method == 'POST':
        employee_id = request.form['employee_id'].upper()
        role = request.form['role']
        password = request.form.get('password', '')
        
        # Admin authentication - two methods:
        # 1. Super Admin with environment password (EMP001 + admin password)
        # 2. Regular employees with admin privileges (their employee credentials)
        if role == 'admin':
            db = get_db()
            
            # Method 1: Super Admin authentication
            if employee_id == ADMIN_EMPLOYEE_ID and password == ADMIN_PASSWORD:
                user = db.execute('SELECT * FROM users WHERE employee_id = ?', (ADMIN_EMPLOYEE_ID,)).fetchone()
                if user:
                    session['user_id'] = user['employee_id']
                    session['user_name'] = user['name']
                    session['role'] = 'admin'
                    flash(f'Welcome Super Admin {user["name"]}! You have administrative access.', 'success')
                    return redirect(url_for('admin_dashboard'))
            
            # Method 2: Employee with admin privileges
            else:
                user = db.execute('SELECT * FROM users WHERE employee_id = ? AND password = ? AND is_admin = 1', 
                                (employee_id, password)).fetchone()
                if user:
                    session['user_id'] = user['employee_id']
                    session['user_name'] = user['name']
                    session['role'] = 'admin'
                    flash(f'Welcome Admin {user["name"]}! You have administrative access.', 'success')
                    return redirect(url_for('admin_dashboard'))
            
            # If neither method worked, show error
            flash('Invalid admin credentials or insufficient privileges. Please try again.', 'error')
            return render_template('login.html', employee_id=employee_id, role=role)
        
        # Regular driver/rider authentication with password validation
        if not password:
            flash('Password is required.', 'error')
            return render_template('login.html', employee_id=employee_id, role=role)
        
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE employee_id = ? AND password = ?', (employee_id, password)).fetchone()
        
        if user:
            session['user_id'] = user['employee_id']
            session['user_name'] = user['name']
            session['role'] = role
            flash(f'Welcome, {user["name"]}! You are logged in as a {role}.', 'success')
            
            if role == 'driver':
                return redirect(url_for('driver_dashboard'))
            else:
                return redirect(url_for('rider_dashboard'))
        else:
            flash('Invalid Employee ID or password. Please try again.', 'error')
            return render_template('login.html', employee_id=employee_id, role=role)
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    """Logout user"""
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/driver')
def driver_dashboard():
    """Driver dashboard"""
    if 'user_id' not in session or session.get('role') != 'driver':
        return redirect(url_for('login'))
    
    db = get_db()
    # Get driver's journeys
    journeys = db.execute('''
        SELECT j.*, COUNT(rr.id) as request_count,
               COUNT(CASE WHEN rr.status = 'pending' THEN 1 END) as pending_count
        FROM journeys j
        LEFT JOIN ride_requests rr ON j.id = rr.journey_id
        WHERE j.driver_id = ? AND j.status = 'active'
        GROUP BY j.id
        ORDER BY j.departure_time
    ''', (session['user_id'],)).fetchall()
    
    # Get pending requests for driver's journeys
    pending_requests = db.execute('''
        SELECT rr.*, j.route_from, j.route_to, j.departure_time, u.name as rider_name
        FROM ride_requests rr
        JOIN journeys j ON rr.journey_id = j.id
        JOIN users u ON rr.rider_id = u.employee_id
        WHERE j.driver_id = ? AND rr.status = 'pending'
        ORDER BY rr.requested_at DESC
    ''', (session['user_id'],)).fetchall()
    
    return render_template('driver_dashboard.html', journeys=journeys, pending_requests=pending_requests)

@app.route('/rider')
def rider_dashboard():
    """Rider dashboard with sorting options"""
    if 'user_id' not in session or session.get('role') != 'rider':
        return redirect(url_for('login'))
    
    # Get sorting parameter
    sort_by = request.args.get('sort', 'time')  # Default sort by time
    
    # Define sorting options
    sort_options = {
        'time': 'j.departure_time',
        'route': 'j.route_from, j.route_to, j.departure_time', 
        'seats': '(j.available_seats - COALESCE(approved_requests.count, 0)) DESC, j.departure_time',
        'cost': '''CASE 
                     WHEN j.cost_method = 'free' THEN 0
                     WHEN j.cost_method = 'fixed' THEN j.cost_amount
                     WHEN j.cost_method = 'split' THEN j.fare_per_person
                     ELSE 999
                   END, j.departure_time'''
    }
    
    # Use provided sort option or default to time
    order_clause = sort_options.get(sort_by, sort_options['time'])
    
    db = get_db()
    # Get available journeys (excluding rider's own if they're also a driver)
    journeys = db.execute(f'''
        SELECT j.*, u.name as driver_name,
               (j.available_seats - COALESCE(approved_requests.count, 0)) as seats_left
        FROM journeys j
        JOIN users u ON j.driver_id = u.employee_id
        LEFT JOIN (
            SELECT journey_id, COUNT(*) as count
            FROM ride_requests
            WHERE status = 'approved'
            GROUP BY journey_id
        ) approved_requests ON j.id = approved_requests.journey_id
        WHERE j.driver_id != ? AND j.status = 'active'
        AND (j.available_seats - COALESCE(approved_requests.count, 0)) > 0
        ORDER BY {order_clause}
    ''', (session['user_id'],)).fetchall()
    
    # Get rider's requests
    my_requests = db.execute('''
        SELECT rr.*, j.route_from, j.route_to, j.departure_time, u.name as driver_name, u.phone as driver_phone
        FROM ride_requests rr
        JOIN journeys j ON rr.journey_id = j.id
        JOIN users u ON j.driver_id = u.employee_id
        WHERE rr.rider_id = ?
        ORDER BY rr.requested_at DESC
    ''', (session['user_id'],)).fetchall()
    
    return render_template('rider_dashboard.html', journeys=journeys, my_requests=my_requests, current_sort=sort_by)

@app.route('/post_journey', methods=['GET', 'POST'])
def post_journey():
    """Post a new journey"""
    if 'user_id' not in session or session.get('role') != 'driver':
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        # Calculate fare per person based on cost method
        cost_method = request.form['cost_method']
        cost_amount = float(request.form['cost_amount']) if request.form['cost_amount'] else 0
        available_seats = int(request.form['available_seats'])
        
        fare_per_person = 0
        if cost_method == 'split' and available_seats > 0:
            fare_per_person = cost_amount / available_seats
        elif cost_method == 'fixed':
            fare_per_person = cost_amount
        
        db = get_db()
        db.execute('''
            INSERT INTO journeys (driver_id, route_from, route_to, pickup_location, destination_location,
                                departure_time, available_seats, cost_method, cost_amount, fare_per_person)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            session['user_id'],
            request.form['route_from'],
            request.form['route_to'],
            request.form['pickup_location'],
            request.form['destination_location'],
            request.form['departure_time'],
            available_seats,
            cost_method,
            cost_amount,
            fare_per_person
        ))
        db.commit()
        flash('Journey posted successfully!', 'success')
        return redirect(url_for('driver_dashboard'))
    
    return render_template('post_journey.html')

@app.route('/request_ride/<int:journey_id>', methods=['POST'])
def request_ride(journey_id):
    """Request to join a journey"""
    if 'user_id' not in session or session.get('role') != 'rider':
        return redirect(url_for('login'))
    
    db = get_db()
    # Check if this is the rider's own journey
    journey = db.execute('''
        SELECT driver_id, route_from, route_to FROM journeys 
        WHERE id = ? AND status = 'active'
    ''', (journey_id,)).fetchone()
    
    if not journey:
        flash('Journey not found or no longer available.', 'error')
        return redirect(url_for('rider_dashboard'))
    
    if journey['driver_id'] == session['user_id']:
        flash('You cannot request a ride on your own journey.', 'warning')
        return redirect(url_for('rider_dashboard'))
    
    # Check if already requested
    existing = db.execute('''
        SELECT * FROM ride_requests 
        WHERE journey_id = ? AND rider_id = ?
    ''', (journey_id, session['user_id'])).fetchone()
    
    if existing:
        flash('You have already requested this ride.', 'warning')
    else:
        # Insert ride request
        db.execute('''
            INSERT INTO ride_requests (journey_id, rider_id)
            VALUES (?, ?)
        ''', (journey_id, session['user_id']))
        db.commit()
        
        # Send notification to driver
        rider = db.execute('SELECT name FROM users WHERE employee_id = ?', (session['user_id'],)).fetchone()
        notify_ride_request(journey['driver_id'], rider['name'], journey['route_from'], journey['route_to'], journey_id)
        
        flash('Ride request sent! The driver will review your request.', 'success')
    
    return redirect(url_for('rider_dashboard'))

@app.route('/respond_request', methods=['POST'])
def respond_request():
    """Approve or reject a ride request"""
    if 'user_id' not in session or session.get('role') != 'driver':
        return redirect(url_for('login'))
    
    request_id = int(request.form['request_id'])
    action = request.form['action']
    
    if action not in ['approve', 'reject']:
        flash('Invalid action.', 'error')
        return redirect(url_for('driver_dashboard'))
    
    db = get_db()
    # Verify this request belongs to driver's journey and get journey info
    request_data = db.execute('''
        SELECT rr.*, j.driver_id, j.available_seats, j.route_from, j.route_to
        FROM ride_requests rr
        JOIN journeys j ON rr.journey_id = j.id
        WHERE rr.id = ?
    ''', (request_id,)).fetchone()
    
    if not request_data or request_data['driver_id'] != session['user_id']:
        flash('Invalid request.', 'error')
        return redirect(url_for('driver_dashboard'))
    
    if action == 'approve':
        # Check if there are available seats before approving
        approved_count = db.execute('''
            SELECT COUNT(*) as count
            FROM ride_requests 
            WHERE journey_id = ? AND status = 'approved'
        ''', (request_data['journey_id'],)).fetchone()['count']
        
        if approved_count >= request_data['available_seats']:
            flash(f'Cannot approve request - no seats available for {request_data["route_from"]} → {request_data["route_to"]}', 'error')
            return redirect(url_for('driver_dashboard'))
    
    status = 'approved' if action == 'approve' else 'rejected'
    db.execute('''
        UPDATE ride_requests 
        SET status = ?, responded_at = CURRENT_TIMESTAMP
        WHERE id = ?
    ''', (status, request_id))
    db.commit()
    
    # Send notification to rider
    driver = db.execute('SELECT name, phone FROM users WHERE employee_id = ?', (session['user_id'],)).fetchone()
    driver_phone = driver['phone'] if status == 'approved' else None
    notify_ride_response(request_data['rider_id'], driver['name'], 
                        request_data['route_from'], request_data['route_to'], 
                        status, driver_phone)
    
    flash(f'Request {status}! The rider has been notified.', 'success')
    return redirect(url_for('driver_dashboard'))

@app.route('/admin')
def admin_dashboard():
    """Admin dashboard with comprehensive ride data"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    db = get_db()
    
    # Get all employees for admin management
    all_employees = db.execute('''
        SELECT employee_id, name, email, phone, role, is_admin
        FROM users
        ORDER BY employee_id
    ''').fetchall()
    
    # Get ALL journeys with driver details and request counts (including inactive)
    all_journeys = db.execute('''
        SELECT j.*, u.name as driver_name, u.email as driver_email, u.phone as driver_phone,
               COUNT(rr.id) as total_requests,
               COUNT(CASE WHEN rr.status = 'pending' THEN 1 END) as pending_requests,
               COUNT(CASE WHEN rr.status = 'approved' THEN 1 END) as approved_requests,
               COUNT(CASE WHEN rr.status = 'rejected' THEN 1 END) as rejected_requests
        FROM journeys j
        JOIN users u ON j.driver_id = u.employee_id
        LEFT JOIN ride_requests rr ON j.id = rr.journey_id
        GROUP BY j.id
        ORDER BY j.created_at DESC
    ''').fetchall()
    
    # Get all ride requests with full details
    all_requests = db.execute('''
        SELECT rr.*, 
               j.route_from, j.route_to, j.departure_time, j.cost_method, j.cost_amount,
               u_driver.name as driver_name, u_driver.email as driver_email,
               u_rider.name as rider_name, u_rider.email as rider_email
        FROM ride_requests rr
        JOIN journeys j ON rr.journey_id = j.id
        JOIN users u_driver ON j.driver_id = u_driver.employee_id
        JOIN users u_rider ON rr.rider_id = u_rider.employee_id
        ORDER BY rr.requested_at DESC
    ''').fetchall()
    
    # Get comprehensive summary statistics
    stats = db.execute('''
        SELECT 
            COUNT(DISTINCT j.id) as total_journeys,
            COUNT(DISTINCT CASE WHEN j.status = 'active' THEN j.id END) as active_journeys,
            COUNT(DISTINCT CASE WHEN j.status = 'inactive' THEN j.id END) as inactive_journeys,
            COUNT(DISTINCT j.driver_id) as total_drivers,
            COUNT(DISTINCT rr.rider_id) as total_riders,
            COUNT(rr.id) as total_requests,
            COUNT(CASE WHEN rr.status = 'approved' THEN 1 END) as approved_requests,
            COUNT(CASE WHEN rr.status = 'pending' THEN 1 END) as pending_requests,
            COUNT(DISTINCT u.employee_id) as total_employees
        FROM journeys j
        LEFT JOIN ride_requests rr ON j.id = rr.journey_id,
        users u
    ''').fetchone()
    
    return render_template('admin_dashboard.html', 
                         employees=all_employees,
                         journeys=all_journeys, 
                         requests=all_requests, 
                         stats=stats)

@app.route('/admin/create_employee', methods=['POST'])
def create_employee():
    """Admin create new employee"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    employee_id = request.form['employee_id'].upper()
    name = request.form['name']
    email = request.form['email']
    phone = request.form['phone']
    password = request.form['password']
    
    # Validate input
    if not all([employee_id, name, password]):
        flash('Employee ID, name, and password are required.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    db = get_db()
    
    # Check if employee ID already exists
    existing = db.execute('SELECT * FROM users WHERE employee_id = ?', (employee_id,)).fetchone()
    if existing:
        flash(f'Employee ID {employee_id} already exists.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    try:
        db.execute('''
            INSERT INTO users (employee_id, name, email, phone, password, role)
            VALUES (?, ?, ?, ?, ?, 'both')
        ''', (employee_id, name, email, phone, password))
        db.commit()
        flash(f'Employee {name} ({employee_id}) created successfully!', 'success')
    except Exception as e:
        flash(f'Error creating employee: {str(e)}', 'error')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/reset_password', methods=['POST'])
def reset_password():
    """Admin reset employee password"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    employee_id = request.form['employee_id']
    new_password = request.form['new_password']
    
    # Validate input
    if not all([employee_id, new_password]):
        flash('Employee ID and new password are required.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    db = get_db()
    
    # Check if employee exists
    employee = db.execute('SELECT * FROM users WHERE employee_id = ?', (employee_id,)).fetchone()
    if not employee:
        flash(f'Employee ID {employee_id} not found.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    try:
        db.execute('''
            UPDATE users SET password = ?
            WHERE employee_id = ?
        ''', (new_password, employee_id))
        db.commit()
        flash(f'Password reset successfully for {employee["name"]} ({employee_id})!', 'success')
    except Exception as e:
        flash(f'Error resetting password: {str(e)}', 'error')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/promote_admin', methods=['POST'])
def promote_admin():
    """Admin promote employee to admin status"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    employee_id = request.form['employee_id']
    action = request.form['action']  # 'promote' or 'revoke'
    
    # Validate input
    if not employee_id or action not in ['promote', 'revoke']:
        flash('Invalid request parameters.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    db = get_db()
    
    # Check if employee exists
    employee = db.execute('SELECT * FROM users WHERE employee_id = ?', (employee_id,)).fetchone()
    if not employee:
        flash(f'Employee ID {employee_id} not found.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    # Prevent self-demotion (removing own admin status)
    if action == 'revoke' and employee_id == session['user_id']:
        flash('You cannot revoke your own admin status.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    try:
        new_admin_status = 1 if action == 'promote' else 0
        db.execute('''
            UPDATE users SET is_admin = ?
            WHERE employee_id = ?
        ''', (new_admin_status, employee_id))
        db.commit()
        
        action_text = 'promoted to admin' if action == 'promote' else 'admin status revoked'
        flash(f'{employee["name"]} ({employee_id}) has been {action_text}!', 'success')
    except Exception as e:
        flash(f'Error updating admin status: {str(e)}', 'error')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete_employee', methods=['POST'])
def delete_employee():
    """Admin delete employee"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    employee_id = request.form['employee_id']
    
    # Validate input
    if not employee_id:
        flash('Employee ID is required.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    # Prevent self-deletion
    if employee_id == session['user_id']:
        flash('You cannot delete your own account.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    db = get_db()
    
    # Check if employee exists
    employee = db.execute('SELECT * FROM users WHERE employee_id = ?', (employee_id,)).fetchone()
    if not employee:
        flash(f'Employee ID {employee_id} not found.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    try:
        # Delete all related data first to maintain referential integrity
        
        # Delete notifications for this user
        db.execute('DELETE FROM notifications WHERE user_id = ?', (employee_id,))
        
        # Delete ride requests by this user
        db.execute('DELETE FROM ride_requests WHERE rider_id = ?', (employee_id,))
        
        # Delete ride requests for journeys owned by this user
        db.execute('''
            DELETE FROM ride_requests 
            WHERE journey_id IN (SELECT id FROM journeys WHERE driver_id = ?)
        ''', (employee_id,))
        
        # Delete journeys owned by this user
        db.execute('DELETE FROM journeys WHERE driver_id = ?', (employee_id,))
        
        # Finally delete the user
        db.execute('DELETE FROM users WHERE employee_id = ?', (employee_id,))
        
        db.commit()
        flash(f'Employee {employee["name"]} ({employee_id}) and all related data deleted successfully!', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Error deleting employee: {str(e)}', 'error')
    
    return redirect(url_for('admin_dashboard'))

# ============================================================================
# NOTIFICATION SYSTEM
# ============================================================================

def create_notification(user_id, title, message, notification_type, related_id=None):
    """Create a new notification in the database"""
    db = get_db()
    db.execute('''
        INSERT INTO notifications (user_id, title, message, type, related_id, is_read, created_at)
        VALUES (?, ?, ?, ?, ?, 0, CURRENT_TIMESTAMP)
    ''', (user_id, title, message, notification_type, related_id))
    db.commit()
    
    # Send real-time notification via WebSocket
    socketio.emit('new_notification', {
        'title': title,
        'message': message,
        'type': notification_type,
        'related_id': related_id,
        'timestamp': datetime.now().isoformat()
    }, to=f'user_{user_id}')

def send_email_notification(user_email, subject, message, message_html=None):
    """Send email notification using Replit Mail service"""
    try:
        # Get authentication token from environment
        repl_identity = os.environ.get('REPL_IDENTITY')
        web_repl_renewal = os.environ.get('WEB_REPL_RENEWAL')
        
        if repl_identity:
            auth_token = f"repl {repl_identity}"
        elif web_repl_renewal:
            auth_token = f"depl {web_repl_renewal}"
        else:
            print("Warning: No Replit authentication token found for email service")
            return False
        
        # Prepare email data
        email_data = {
            "to": user_email,
            "subject": subject,
            "text": message
        }
        
        if message_html:
            email_data["html"] = message_html
        
        # Send email via Replit mail service
        response = requests.post(
            "https://connectors.replit.com/api/v2/mailer/send",
            headers={
                "Content-Type": "application/json",
                "X_REPLIT_TOKEN": auth_token,
            },
            json=email_data,
            timeout=10
        )
        
        if response.status_code == 200:
            print(f"Email sent successfully to {user_email}")
            return True
        else:
            print(f"Failed to send email: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        print(f"Error sending email: {str(e)}")
        return False

def notify_ride_request(driver_id, rider_name, route_from, route_to, journey_id):
    """Send notification for new ride request"""
    # Get driver info
    db = get_db()
    driver = db.execute('SELECT * FROM users WHERE employee_id = ?', (driver_id,)).fetchone()
    
    if driver:
        # Create in-app notification
        title = "New Ride Request"
        message = f"{rider_name} has requested to join your ride from {route_from} to {route_to}"
        create_notification(driver_id, title, message, 'ride_request', journey_id)
        
        # Send email notification
        if driver['email']:
            email_subject = f"Hexaride: New ride request from {rider_name}"
            email_message = f"""
Hello {driver['name']},

You have received a new ride request!

Rider: {rider_name}
Route: {route_from} → {route_to}

Please log into Hexaride to approve or reject this request.

Best regards,
Hexaride Team
            """.strip()
            
            send_email_notification(driver['email'], email_subject, email_message)

def notify_ride_response(rider_id, driver_name, route_from, route_to, status, driver_phone=None):
    """Send notification for ride request response"""
    # Get rider info
    db = get_db()
    rider = db.execute('SELECT * FROM users WHERE employee_id = ?', (rider_id,)).fetchone()
    
    if rider:
        # Create in-app notification
        if status == 'approved':
            title = "Ride Request Approved! 🎉"
            message = f"{driver_name} has approved your ride request from {route_from} to {route_to}"
            if driver_phone:
                message += f". Contact: {driver_phone}"
        else:
            title = "Ride Request Declined"
            message = f"{driver_name} has declined your ride request from {route_from} to {route_to}"
        
        create_notification(rider_id, title, message, f'ride_{status}')
        
        # Send email notification
        if rider['email']:
            email_subject = f"Hexaride: Ride request {status}"
            if status == 'approved':
                email_message = f"""
Hello {rider['name']},

Great news! Your ride request has been approved.

Driver: {driver_name}
Route: {route_from} → {route_to}
{f'Contact: {driver_phone}' if driver_phone else ''}

Have a safe trip!

Best regards,
Hexaride Team
                """.strip()
            else:
                email_message = f"""
Hello {rider['name']},

Unfortunately, your ride request has been declined.

Driver: {driver_name}
Route: {route_from} → {route_to}

Don't worry! There are other rides available. Check the rider dashboard for more options.

Best regards,
Hexaride Team
                """.strip()
            
            send_email_notification(rider['email'], email_subject, email_message)

# ============================================================================
# WEBSOCKET EVENTS
# ============================================================================

@socketio.on('connect')
def on_connect():
    """Handle WebSocket connection"""
    if 'user_id' in session:
        user_id = session['user_id']
        join_room(f'user_{user_id}')
        print(f"User {user_id} connected to notifications")

@socketio.on('disconnect')
def on_disconnect():
    """Handle WebSocket disconnection"""
    if 'user_id' in session:
        user_id = session['user_id']
        leave_room(f'user_{user_id}')
        print(f"User {user_id} disconnected from notifications")

@socketio.on('mark_notification_read')
def mark_notification_read(data):
    """Mark notification as read"""
    if 'user_id' in session:
        notification_id = data.get('notification_id')
        if notification_id:
            db = get_db()
            db.execute('''
                UPDATE notifications 
                SET is_read = 1 
                WHERE id = ? AND user_id = ?
            ''', (notification_id, session['user_id']))
            db.commit()

# ============================================================================
# API ROUTES FOR NOTIFICATIONS
# ============================================================================

@app.route('/api/notifications')
def get_notifications():
    """Get user's notifications"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    db = get_db()
    notifications = db.execute('''
        SELECT * FROM notifications 
        WHERE user_id = ? 
        ORDER BY created_at DESC 
        LIMIT 20
    ''', (session['user_id'],)).fetchall()
    
    return jsonify([dict(notification) for notification in notifications])

@app.route('/api/notifications/unread_count')
def get_unread_count():
    """Get count of unread notifications"""
    if 'user_id' not in session:
        return jsonify({'count': 0})
    
    db = get_db()
    count = db.execute('''
        SELECT COUNT(*) as count 
        FROM notifications 
        WHERE user_id = ? AND is_read = 0
    ''', (session['user_id'],)).fetchone()
    
    return jsonify({'count': count['count']})

if __name__ == '__main__':
    init_db()
    socketio.run(app, debug=True, host='0.0.0.0', port=5000, use_reloader=True, log_output=True)