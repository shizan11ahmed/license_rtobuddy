"""
RTO Buddy - License Management Dashboard
========================================
Internal tool for generating and managing license serials.

Usage:
    pip install flask
    python serial_dashboard.py
    Open: http://127.0.0.1:5000

This dashboard is DEVELOPER ONLY - never distribute to users.

Company: Vyke Retail Private Limited
App: RTO Buddy
"""

import os
import hmac
import hashlib
import base64
import sqlite3
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash

# ============================================================================
# SECRET KEY - MUST BE IDENTICAL TO licensing/crypto.py
# ============================================================================
SECRET = b"f3d17c98b8f84eaab73e1f7a45d91cf0c4f11557c9ce0b19a1ddeaec8d927aa8"
# ============================================================================

app = Flask(__name__)
app.secret_key = 'rto-buddy-dashboard-secret-key-2024'

# Database file path
DB_PATH = os.path.join(os.path.dirname(__file__), 'licenses.db')


def get_db():
    """Get database connection."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize database tables."""
    conn = get_db()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS licenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            hardware_id TEXT NOT NULL,
            serial TEXT NOT NULL,
            created_at TEXT NOT NULL,
            suggested_expires_at TEXT NOT NULL,
            notes TEXT DEFAULT '',
            status TEXT DEFAULT 'generated'
        )
    ''')
    conn.commit()
    conn.close()


def generate_serial(user_id: str, hardware_id: str) -> str:
    """Generate serial using HMAC-SHA256."""
    message = f"{user_id}|{hardware_id}".encode("utf-8")
    digest = hmac.new(SECRET, message, hashlib.sha256).digest()
    serial = base64.urlsafe_b64encode(digest[:16]).decode().rstrip("=")
    return serial


@app.route('/')
def index():
    """List all licenses with optional search."""
    conn = get_db()
    
    # Get search parameters
    search_user = request.args.get('user_id', '').strip()
    search_hw = request.args.get('hardware_id', '').strip()
    search_serial = request.args.get('serial', '').strip()
    
    # Build query
    query = "SELECT * FROM licenses WHERE 1=1"
    params = []
    
    if search_user:
        query += " AND user_id LIKE ?"
        params.append(f"%{search_user}%")
    if search_hw:
        query += " AND hardware_id LIKE ?"
        params.append(f"%{search_hw}%")
    if search_serial:
        query += " AND serial LIKE ?"
        params.append(f"%{search_serial}%")
    
    query += " ORDER BY id DESC"
    
    licenses = conn.execute(query, params).fetchall()
    conn.close()
    
    return render_template('index.html', licenses=licenses,
                          search_user=search_user, search_hw=search_hw, 
                          search_serial=search_serial)


@app.route('/new', methods=['GET', 'POST'])
def new_license():
    """Create new license."""
    if request.method == 'POST':
        user_id = request.form.get('user_id', '').strip()
        hardware_id = request.form.get('hardware_id', '').strip()
        notes = request.form.get('notes', '').strip()
        
        if not user_id or not hardware_id:
            flash('User ID and Hardware ID are required', 'error')
            return render_template('new_license.html')
        
        # Generate serial
        serial = generate_serial(user_id, hardware_id)
        
        # Calculate dates
        now = datetime.now()
        created_at = now.strftime('%Y-%m-%d %H:%M:%S')
        expires_at = (now + timedelta(days=365)).strftime('%Y-%m-%d')
        
        # Save to database
        conn = get_db()
        cursor = conn.execute('''
            INSERT INTO licenses (user_id, hardware_id, serial, created_at, 
                                 suggested_expires_at, notes, status)
            VALUES (?, ?, ?, ?, ?, ?, 'generated')
        ''', (user_id, hardware_id, serial, created_at, expires_at, notes))
        license_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        flash('License generated successfully!', 'success')
        return redirect(url_for('license_detail', license_id=license_id))
    
    return render_template('new_license.html')


@app.route('/license/<int:license_id>')
def license_detail(license_id):
    """View license details."""
    conn = get_db()
    license = conn.execute('SELECT * FROM licenses WHERE id = ?', 
                          (license_id,)).fetchone()
    conn.close()
    
    if not license:
        flash('License not found', 'error')
        return redirect(url_for('index'))
    
    return render_template('license_detail.html', license=license)


@app.route('/license/<int:license_id>/update', methods=['POST'])
def update_license(license_id):
    """Update license status and notes."""
    status = request.form.get('status', 'generated')
    notes = request.form.get('notes', '')
    
    conn = get_db()
    conn.execute('UPDATE licenses SET status = ?, notes = ? WHERE id = ?',
                (status, notes, license_id))
    conn.commit()
    conn.close()
    
    flash('License updated successfully!', 'success')
    return redirect(url_for('license_detail', license_id=license_id))


@app.errorhandler(404)
def not_found(e):
    """Handle 404 errors."""
    return render_template('index.html', licenses=[], error='Page not found'), 404


def create_app():
    """Create and configure the Flask app."""
    init_db()
    return app

if __name__ == '__main__':
    print("=" * 60)
    print("RTO Buddy - License Dashboard")
    print("Internal Use Only - Do Not Distribute")
    print("=" * 60)
    print(f"Database: {DB_PATH}")
    
    # Use PORT from environment (for Railway) or default to 5000
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', 'true').lower() == 'true'
    
    print(f"Starting server on port: {port}")
    print("=" * 60)
    
    init_db()
    app.run(debug=debug, host='0.0.0.0', port=port)
else:
    # For production (gunicorn)
    init_db()

