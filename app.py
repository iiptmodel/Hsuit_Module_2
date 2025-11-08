import os
import tempfile
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import whisper
from lol import summarize_text
import re
import uuid
from sqlalchemy import text
from werkzeug.utils import secure_filename # <-- NEW: Import for safe filenames

# --- NEW: Imports for file extraction ---
import pdfplumber
import docx
import mimetypes

# --- App Configuration ---
app = Flask(__name__)

# --- Load from Environment Variables for Security ---
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'a_very_secret_key_change_this_for_prod')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'postgresql://postgres:root@localhost:5432/postgres')

# --- NEW: File Upload Config ---
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB max upload size
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'docx'}

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

# --- Whisper Model ---
print("Loading Whisper model...")
model = whisper.load_model("base")
print("Whisper model loaded.")

# --- (Database Models: User, Summary - No Change) ---
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(50), nullable=False) # 'patient' or 'doctor'
    summaries = db.relationship('Summary', backref='patient', lazy=True, foreign_keys='Summary.patient_id')
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Summary(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    transcription = db.Column(db.Text, nullable=False)
    summary_text = db.Column(db.Text, nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    session_id = db.Column(db.String(36), default=lambda: str(uuid.uuid4()), nullable=False)
    session_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    appointment_date = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), default='pending')  # 'pending', 'approved', 'rejected', 'scheduled', 'completed', 'cancelled'
    notes = db.Column(db.Text)
    patient_notes = db.Column(db.Text)  # Additional notes from patient
    change_request = db.Column(db.Text)  # Patient's change request
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    patient = db.relationship('User', foreign_keys=[patient_id], backref='appointments_as_patient')
    doctor = db.relationship('User', foreign_keys=[doctor_id], backref='appointments_as_doctor')


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# --- (Authentication Routes: login, register, logout - No Change) ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Login Unsuccessful. Please check username and password', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        name = request.form.get('name')
        username = request.form.get('username')
        password = request.form.get('password')
        role = request.form.get('role')
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash('Username already exists. Please choose a different one.', 'warning')
            return redirect(url_for('register'))
        new_user = User(name=name, username=username, role=role)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()
        flash('Your account has been created! You are now able to log in', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))
# --- (End of Auth Routes) ---


# --- (Core App Routes: dashboard, chat_session, patient_detail - No Change) ---
@app.route('/')
@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'doctor':
        patients = User.query.filter_by(role='patient').all()
        appointments = Appointment.query.filter_by(doctor_id=current_user.id).order_by(Appointment.appointment_date.desc()).all()
        return render_template('dashboard_doctor.html', patients=patients, appointments=appointments)
    else: # Patient
        sessions_query = db.session.query(
            Summary.session_id,
            db.func.max(Summary.session_date).label('last_message_time')
        ).filter_by(
            patient_id=current_user.id
        ).group_by(
            Summary.session_id
        ).order_by(
            db.func.max(Summary.session_date).desc()
        ).all()
        
        # Fetch appointments for the patient dashboard
        appointments = Appointment.query.filter_by(patient_id=current_user.id).order_by(Appointment.appointment_date.desc()).all()

        current_session_id = sessions_query[0].session_id if sessions_query else None
        current_chat_messages = []
        if current_session_id:
            current_chat_messages = Summary.query.filter(
                Summary.session_id == current_session_id, 
                Summary.patient_id == current_user.id
            ).order_by(Summary.timestamp.asc()).all()

        return render_template(
            'dashboard_patient.html',
            summaries=current_chat_messages,
            sessions=sessions_query,
            current_session_id=current_session_id,
            appointments=appointments # Pass appointments to the template
        )

@app.route('/chat/<session_id>')
@login_required
def chat_session(session_id):
    if current_user.role != 'patient':
        return redirect(url_for('dashboard'))
    sessions_query = db.session.query(
        Summary.session_id, 
        db.func.max(Summary.session_date).label('last_message_time')
    ).filter_by(
        patient_id=current_user.id
    ).group_by(
        Summary.session_id
    ).order_by(
        db.func.max(Summary.session_date).desc()
    ).all()
    chat_messages = Summary.query.filter(
        Summary.session_id == session_id,
        Summary.patient_id == current_user.id 
    ).order_by(Summary.timestamp.asc()).all()
    
    if not chat_messages and not sessions_query:
        return redirect(url_for('dashboard'))

    return render_template(
        'dashboard_patient.html', 
        summaries=chat_messages, 
        sessions=sessions_query,
        current_session_id=session_id
    )

@app.route('/patient/<int:patient_id>')
@login_required
def patient_detail(patient_id):
    if current_user.role != 'doctor':
        flash('You do not have permission to view this page.', 'danger')
        return redirect(url_for('dashboard'))
    patient = db.session.get(User, patient_id)
    if not patient:
        flash('Patient not found.', 'danger')
        return redirect(url_for('dashboard'))
    if patient.role != 'patient':
        flash('Invalid patient ID.', 'danger')
        return redirect(url_for('dashboard'))
    summaries = Summary.query.filter_by(patient_id=patient.id).order_by(Summary.timestamp.desc()).all()
    appointments = Appointment.query.filter_by(patient_id=patient.id, doctor_id=current_user.id).order_by(Appointment.appointment_date.desc()).all()
    return render_template('patient_detail.html', patient=patient, summaries=summaries, appointments=appointments)
# --- (End of Core App Routes) ---


# --- API Routes ---

# --- (transcribe_audio - No Change) ---
@app.route('/transcribe', methods=['POST'])
@login_required
def transcribe_audio():
    if 'audio_data' not in request.files:
        return jsonify({'error': 'No audio file found'}), 400
    audio_file = request.files['audio_data']
    with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp_file:
        temp_filename = tmp_file.name
        audio_file.save(temp_filename)
    try:
        result = model.transcribe(temp_filename, fp16=False)
        transcribed_text = result['text'].strip()
        return jsonify({'transcription': transcribed_text})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if os.path.exists(temp_filename):
            os.remove(temp_filename)

# --- (AI Safety Guardrails - No Change) ---
MAX_TEXT_LENGTH = 100000
DANGEROUS_KEYWORDS = [
    'diagnose', 'diagnosis', 'prescribe', 'prescription', 'recommend',
    'treatment', 'you have', 'you should take', 'medicine', 'drug',
    'condition is', 'suffer from', 'you are'
]
def is_summary_safe(summary_text: str) -> bool:
    text_lower = summary_text.lower() if summary_text else ""
    text_lower = re.sub(r'(note|disclaimer)[:\s\-]*.*$', '', text_lower, flags=re.IGNORECASE | re.DOTALL)
    text_lower = re.sub(r'does not provide diagnoses? or treatment recommendations?', '', text_lower, flags=re.IGNORECASE)
    for keyword in DANGEROUS_KEYWORDS:
        if keyword in text_lower:
            print(f"--- SAFETY CHECK FAILED: Found keyword '{keyword}' in summary (post-cleaning) ---")
            return False
    return True
# --- (End of Guardrails) ---


# --- NEW: Helper function to check allowed extensions ---
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# --- NEW: Helper function to extract text from files ---
def extract_text_from_file(filepath):
    text = ""
    if filepath.lower().endswith('.pdf'):
        with pdfplumber.open(filepath) as pdf:
            for page in pdf.pages:
                text += page.extract_text() + "\n"
    elif filepath.lower().endswith('.docx'):
        doc = docx.Document(filepath)
        for para in doc.paragraphs:
            text += para.text + "\n"
    elif filepath.lower().endswith('.txt'):
        with open(filepath, 'r', encoding='utf-8') as f:
            text = f.read()
    else:
        raise ValueError("Unsupported file type")
    return text.strip()

# --- NEW: Refactored summary processing logic ---
def _process_and_save_summary(transcribed_text, session_id):
    if len(transcribed_text) > MAX_TEXT_LENGTH:
        return jsonify({'error': f'Input text exceeds maximum length of {MAX_TEXT_LENGTH} characters.'}), 413

    # Use the 'llama3' model as defined in lol.py
    summary_text = summarize_text(transcribed_text, model="llama3") 
    
    if not is_summary_safe(summary_text):
        print(f"Blocked unsafe summary for user {current_user.id}: {summary_text}")
        return jsonify({'error': 'The generated summary was blocked for safety reasons.'}), 400

    if current_user.role == 'patient':
        try:
            is_new_session = False
            if not session_id or session_id == 'null':
                session_id = str(uuid.uuid4())
                is_new_session = True
            
            session_date = datetime.utcnow()

            new_summary = Summary(
                transcription=transcribed_text,
                summary_text=summary_text,
                patient_id=current_user.id,
                session_id=session_id,
                session_date=session_date
            )
            db.session.add(new_summary)
            db.session.commit()
            
            return jsonify({
                'summary': new_summary.summary_text,
                'transcription': transcribed_text,
                'summary_id': new_summary.id,
                'session_id': new_summary.session_id,
                'timestamp': new_summary.timestamp.strftime('%H:%M'),
                'is_new_session': is_new_session
            }), 200

        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to save summary: {e}'}), 500
            
    return jsonify({'error': 'Unauthorized'}), 403

# --- MODIFIED: /summarize route now uses the refactored function ---
@app.route('/summarize', methods=['POST'])
@login_required
def summarize_request():
    data = request.get_json()
    if not data or 'text' not in data:
        return jsonify({'error': 'No text provided'}), 400
    
    transcribed_text = data['text']
    session_id = data.get('session_id')
    
    return _process_and_save_summary(transcribed_text, session_id)


# --- NEW: Endpoint for file upload and summarization ---
@app.route('/upload_and_summarize', methods=['POST'])
@login_required
def upload_and_summarize():
    if 'file_upload' not in request.files:
        return jsonify({'error': 'No file part in request'}), 400
    
    file = request.files['file_upload']
    session_id = request.form.get('session_id')
    
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], f"{uuid.uuid4()}_{filename}")
        
        try:
            file.save(filepath)
            
            # Extract text from the saved file
            transcribed_text = extract_text_from_file(filepath)
            
            if not transcribed_text:
                return jsonify({'error': 'Could not extract text from file.'}), 400
            
            # Use the same refactored logic
            return _process_and_save_summary(transcribed_text, session_id)

        except ValueError as ve:
            return jsonify({'error': str(ve)}), 400
        except Exception as e:
            return jsonify({'error': f'An error occurred: {e}'}), 500
        finally:
            # Clean up the uploaded file
            if os.path.exists(filepath):
                os.remove(filepath)
    else:
        return jsonify({'error': 'File type not allowed'}), 400


# --- (delete_summary & delete_session - No Change) ---
@app.route('/delete_summary/<int:summary_id>', methods=['DELETE'])
@login_required
def delete_summary(summary_id):
    summary = db.session.get(Summary, summary_id)
    if not summary:
        return jsonify({'error': 'Summary not found'}), 404
    
    if summary.patient_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403

    try:
        db.session.delete(summary)
        db.session.commit()
        return jsonify({'message': 'Summary deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to delete summary: {e}'}), 500

@app.route('/delete_session/<session_id>', methods=['POST'])
@login_required
def delete_session(session_id):
    if current_user.role != 'patient':
        return jsonify({'error': 'Unauthorized'}), 403

    try:
        summaries = Summary.query.filter_by(
            session_id=session_id,
            patient_id=current_user.id
        ).all()

        if not summaries:
            flash('Session not found or you do not have permission to delete it.', 'warning')
            return redirect(url_for('dashboard'))

        for summary in summaries:
            db.session.delete(summary)

        db.session.commit()
        flash('Chat session deleted.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting session: {e}', 'danger')

    return redirect(url_for('dashboard'))

# --- Appointment Routes ---

@app.route('/create_appointment/<int:patient_id>', methods=['GET', 'POST'])
@login_required
def create_appointment(patient_id):
    if current_user.role != 'doctor':
        flash('You do not have permission to create appointments.', 'danger')
        return redirect(url_for('dashboard'))

    patient = db.session.get(User, patient_id)
    if not patient or patient.role != 'patient':
        flash('Patient not found.', 'danger')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        appointment_date_str = request.form.get('appointment_date')
        notes = request.form.get('notes')

        try:
            appointment_date = datetime.strptime(appointment_date_str, '%Y-%m-%dT%H:%M')
            new_appointment = Appointment(
                patient_id=patient_id,
                doctor_id=current_user.id,
                appointment_date=appointment_date,
                notes=notes
            )
            db.session.add(new_appointment)
            db.session.commit()
            flash('Appointment created successfully.', 'success')
            return redirect(url_for('patient_detail', patient_id=patient_id))
        except ValueError:
            flash('Invalid date format.', 'danger')
        except Exception as e:
            db.session.rollback()
            flash(f'Error creating appointment: {e}', 'danger')

    return render_template('create_appointment.html', patient=patient)

@app.route('/appointment/<int:appointment_id>/download')
@login_required
def download_appointment_letter(appointment_id):
    appointment = db.session.get(Appointment, appointment_id)
    if not appointment:
        flash('Appointment not found.', 'danger')
        return redirect(url_for('dashboard'))

    # Check if user is the patient or the doctor for this appointment
    if current_user.id != appointment.patient_id and current_user.id != appointment.doctor_id:
        flash('You do not have permission to view this appointment.', 'danger')
        return redirect(url_for('dashboard'))

    # Generate simple PDF content (in a real app, use a proper PDF library)
    letter_content = f"""
    Appointment Letter

    Patient: {appointment.patient.name}
    Doctor: {appointment.doctor.name}
    Date: {appointment.appointment_date.strftime('%Y-%m-%d %H:%M')}
    Status: {appointment.status.title()}

    Notes: {appointment.notes or 'No additional notes'}

    This is an official appointment confirmation.
    """

    # For now, return as text file. In production, use reportlab or similar for PDF
    from flask import Response
    response = Response(letter_content, mimetype='text/plain')
    response.headers['Content-Disposition'] = f'attachment; filename=appointment_{appointment_id}.txt'
    return response

@app.route('/request_appointment_change/<int:appointment_id>', methods=['POST'])
@login_required
def request_appointment_change(appointment_id):
    if current_user.role != 'patient':
        return jsonify({'error': 'Only patients can request changes'}), 403

    appointment = db.session.get(Appointment, appointment_id)
    if not appointment or appointment.patient_id != current_user.id:
        return jsonify({'error': 'Appointment not found'}), 404

    data = request.get_json()
    new_date_str = data.get('new_date')
    reason = data.get('reason')

    try:
        new_date = datetime.fromisoformat(new_date_str)
        # Store change request in dedicated field
        appointment.change_request = f"Requested new date: {new_date.strftime('%Y-%m-%d %H:%M')}. Reason: {reason}"
        appointment.status = 'pending'  # Reset to pending for doctor review
        db.session.commit()
        return jsonify({'message': 'Change request submitted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# --- NEW: Patient appointment management routes ---
@app.route('/appointments')
@login_required
def appointments():
    if current_user.role != 'patient':
        flash('You do not have permission to view this page.', 'danger')
        return redirect(url_for('dashboard'))

    appointments = Appointment.query.filter_by(patient_id=current_user.id).order_by(Appointment.appointment_date.desc()).all()
    return render_template('appointments_patient.html', appointments=appointments)

@app.route('/appointment/<int:appointment_id>/approve', methods=['POST'])
@login_required
def approve_appointment(appointment_id):
    if current_user.role != 'patient':
        return jsonify({'error': 'Only patients can approve appointments'}), 403

    appointment = db.session.get(Appointment, appointment_id)
    if not appointment or appointment.patient_id != current_user.id:
        return jsonify({'error': 'Appointment not found'}), 404

    if appointment.status != 'pending':
        return jsonify({'error': 'Appointment is not pending approval'}), 400

    try:
        appointment.status = 'approved'
        appointment.change_request = None # Clear any pending change request
        db.session.commit()
        return jsonify({'message': 'Appointment approved successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/appointment/<int:appointment_id>/reject', methods=['POST'])
@login_required
def reject_appointment(appointment_id):
    if current_user.role != 'patient':
        return jsonify({'error': 'Only patients can reject appointments'}), 403

    appointment = db.session.get(Appointment, appointment_id)
    if not appointment or appointment.patient_id != current_user.id:
        return jsonify({'error': 'Appointment not found'}), 404

    if appointment.status != 'pending':
        return jsonify({'error': 'Appointment is not pending approval'}), 400

    data = request.get_json() or {}
    reason = data.get('reason', '')
    try:
        appointment.status = 'rejected'
        appointment.patient_notes = f"Rejected: {reason}"
        db.session.commit()
        return jsonify({'message': 'Appointment rejected successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# --- NEW: Doctor appointment management routes ---
@app.route('/appointment/<int:appointment_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_appointment(appointment_id):
    if current_user.role != 'doctor':
        flash('You do not have permission to edit appointments.', 'danger')
        return redirect(url_for('dashboard'))

    appointment = db.session.get(Appointment, appointment_id)
    if not appointment or appointment.doctor_id != current_user.id:
        flash('Appointment not found.', 'danger')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        appointment_date_str = request.form.get('appointment_date')
        notes = request.form.get('notes')

        try:
            appointment_date = datetime.strptime(appointment_date_str, '%Y-%m-%dT%H:%M')
            appointment.appointment_date = appointment_date
            appointment.notes = notes
            appointment.status = 'scheduled'  # Reset status after edit
            appointment.change_request = None  # Clear change request
            db.session.commit()
            flash('Appointment updated successfully.', 'success')
            return redirect(url_for('patient_detail', patient_id=appointment.patient_id))
        except ValueError:
            flash('Invalid date format.', 'danger')
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating appointment: {e}', 'danger')

    return render_template('edit_appointment.html', appointment=appointment)

# --- Main Run ---
if __name__ == '__main__':
    with app.app_context():
        # Remember to remove the db.drop_all() block
        # if you used it for migration
        db.create_all()
    
    app.run(debug=True, use_reloader=False, port=5000)