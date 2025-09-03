import sqlite3
from flask import Flask, render_template, request, g, redirect, url_for
from verifier import get_file_hash, get_folder_hash, compare_folders
import os
import secrets
import time
from datetime import datetime, timedelta
import json

# --- App Setup ---
app = Flask(__name__)
app.config['DATABASE'] = 'verifications.db'
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


# --- Database Functions ---
def get_db():
    """Opens a new database connection if there is none for the current context."""
    if 'db' not in g:
        g.db = sqlite3.connect(
            app.config['DATABASE'],
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(e=None):
    """Closes the database connection at the end of the request."""
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    """Initializes the database using the schema.sql file."""
    db = get_db()
    with app.open_resource('schema.sql', mode='r') as f:
        db.cursor().executescript(f.read())
    db.commit()
    print("Initialized the database.")

@app.cli.command('init-db')
def init_db_command():
    """Adds a command-line command to initialize the database."""
    init_db()


# --- Cleanup Function ---
def cleanup_old_files():
    """Deletes files in the upload folder older than 24 hours."""
    try:
        now = time.time()
        cutoff = now - (24 * 60 * 60) # 24 hours in seconds

        for filename in os.listdir(app.config['UPLOAD_FOLDER']):
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            if os.path.isfile(filepath):
                file_mod_time = os.path.getmtime(filepath)
                if file_mod_time < cutoff:
                    os.remove(filepath)
                    print(f"Cleaned up old file: {filename}")
    except Exception as e:
        print(f"Error during file cleanup: {e}")


# --- Website Routes ---
@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        file = request.files.get('file')
        if not file or file.filename == '':
            return redirect(request.url)

        unique_id = secrets.token_hex(8)
        # Save the original file with a unique name
        original_filename = f"{unique_id}_original_{file.filename}"
        original_path = os.path.join(app.config['UPLOAD_FOLDER'], original_filename)
        file.save(original_path)

        # Calculate the single hash for the record
        if file.filename.lower().endswith('.zip'):
            hash_value = get_folder_hash(original_path)
        else:
            with open(original_path, 'rb') as f:
                hash_value = get_file_hash(f)
        
        db = get_db()
        db.execute(
            'INSERT INTO transactions (unique_id, filename, original_hash, status) VALUES (?, ?, ?, ?)',
            (unique_id, file.filename, hash_value, 'Pending Verification')
        )
        db.commit()
        return redirect(url_for('verify', unique_id=unique_id))

    # Run cleanup every time the homepage is loaded.
    cleanup_old_files() 
    
    db = get_db()
    transactions = db.execute('SELECT * FROM transactions ORDER BY timestamp DESC LIMIT 15').fetchall()
    return render_template('index.html', transactions=transactions)

@app.route('/verify/<unique_id>', methods=['GET', 'POST'])
def verify(unique_id):
    db = get_db()
    transaction = db.execute('SELECT * FROM transactions WHERE unique_id = ?', (unique_id,)).fetchone()
    if not transaction:
        return "Transaction not found", 404

    if request.method == 'POST':
        received_file = request.files.get('file')
        if not received_file or received_file.filename == '':
            return redirect(request.url)

        original_filename = f"{unique_id}_original_{transaction['filename']}"
        original_path = os.path.join(app.config['UPLOAD_FOLDER'], original_filename)
        
        received_filename = f"{unique_id}_received_{received_file.filename}"
        received_path = os.path.join(app.config['UPLOAD_FOLDER'], received_filename)
        received_file.save(received_path)

        comparison_result = None
        is_folder = transaction['filename'].lower().endswith('.zip')

        # Error handling for corrupted files
        try:
            if is_folder:
                comparison_result = compare_folders(original_path, received_path)
                received_hash = get_folder_hash(received_path)
            else: # It's a single file
                with open(received_path, 'rb') as f:
                    received_hash = get_file_hash(f)
                
                if transaction['original_hash'] == received_hash:
                     comparison_result = {"modified": [], "created": [], "deleted": []}
                else:
                     comparison_result = {"modified": [transaction['filename']], "created": [], "deleted": []}
        except Exception as e:
            print(f"Error processing file: {e}")
            os.remove(received_path) # Clean up the bad file
            return render_template('error.html', message="Could not process the uploaded file. It may be corrupted or in an invalid format.")

        os.remove(received_path)

        total_changes = sum(len(v) for v in comparison_result.values())
        status = "Matched ✅" if total_changes == 0 else "Mismatched 🚨"
        
        # Convert comparison details to a JSON string to store in the DB
        details_json = json.dumps(comparison_result)

        db.execute(
            'UPDATE transactions SET received_hash = ?, status = ?, comparison_details = ? WHERE unique_id = ?',
            (received_hash, status, details_json, unique_id)
        )
        db.commit()
        
        # After verifying, redirect to the result page
        return redirect(url_for('result', unique_id=unique_id))

    return render_template('verify.html', transaction=transaction)

@app.route('/result/<unique_id>')
def result(unique_id):
    db = get_db()
    transaction = db.execute('SELECT * FROM transactions WHERE unique_id = ?', (unique_id,)).fetchone()
    
    if not transaction or not transaction['comparison_details']:
        # If no result exists yet, send them to the verify page
        return redirect(url_for('verify', unique_id=unique_id))
        
    # Load the comparison details from the JSON string in the database
    comparison_result = json.loads(transaction['comparison_details'])
    
    return render_template('result.html', transaction=transaction, comparison=comparison_result, status=transaction['status'])