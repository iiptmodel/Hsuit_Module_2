🩺 AI-Powered Medical Transcription & Summary Assistant
📘 Overview

This project is an AI-driven medical transcription and summarization web application built using Flask, Whisper, and Ollama (LLaMA3).
It allows patients to record or upload symptom descriptions, which are then automatically transcribed and summarized into a structured medical summary.
Doctors can view their patients’ summaries for quick understanding and follow-up.

This solution aims to simplify doctor-patient interactions, reduce manual note-taking, and provide a smart digital assistant for clinical environments.

🚀 Key Features
👩‍⚕️ For Patients:

Record voice descriptions of symptoms using the browser.

Upload or type text input for summarization.

Automatic speech-to-text transcription using OpenAI’s Whisper model.

Generate structured summaries with Ollama’s LLaMA3 model.

View and manage past summaries in the dashboard.

🧑‍⚕️ For Doctors:

Access all registered patients.

View each patient’s detailed transcription and structured summary history.

⚙️ System Features:

Secure user authentication (patient/doctor) via Flask-Login.

Role-based dashboards for patients and doctors.

PostgreSQL database integration for storing users and summaries.

AI Integration:

Whisper → for speech recognition.

LLaMA3 (Ollama) → for medical text summarization.

🧩 Tech Stack
Component	Technology
Backend Framework	Flask (Python)
Database	PostgreSQL (via SQLAlchemy ORM)
Authentication	Flask-Login
AI Models	Whisper (Speech-to-Text), LLaMA3 (Summarization via Ollama)
Frontend	HTML, CSS, JavaScript
Deployment Ready	Localhost (Flask) or Cloud (Render, Heroku, etc.)
🧠 Architecture Overview
Patient (Frontend)
     ↓
Audio / Text Input
     ↓
Flask Backend (app.py)
     ├── /transcribe → Whisper model → Text transcription
     ├── /summarize → LLaMA3 via Ollama → Structured Summary
     ↓
PostgreSQL Database
     ↓
Doctor Dashboard → Patient Summaries

📂 Project Structure
📁 Project Root
│
├── app.py                  # Main Flask application and route handling
├── lol.py                  # Summarization logic using Ollama (LLaMA3)
├── wisper.py               # Push-to-talk Whisper interface (CLI tool)
│
├── templates/              # HTML frontend templates
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard_patient.html
│   ├── dashboard_doctor.html
│   └── patient_detail.html
│
├── static/                 # JS, CSS, and other static assets
│
├── requirements.txt        # Required Python dependencies
└── README.md               # Project Documentation

🧾 Database Models
User Table
Field	Type	Description
id	Integer (Primary Key)	Unique user ID
name	String	Full name
username	String (unique)	Login username
password_hash	String	Securely hashed password
role	String	Either patient or doctor
Summary Table
Field	Type	Description
id	Integer (Primary Key)	Unique summary ID
timestamp	DateTime	Time of summary creation
transcription	Text	Transcribed text from audio
summary_text	Text	Structured summary text
patient_id	Foreign Key	References User.id
⚙️ Installation & Setup
🪜 Prerequisites

Python 3.9 or above

PostgreSQL installed and running

Ollama installed locally (for LLaMA3 model)

Whisper library support

🧩 Steps

Clone the Repository

git clone <repo-url>
cd <project-folder>


Create and Activate Virtual Environment

python -m venv venv
venv\Scripts\activate   # On Windows
# or
source venv/bin/activate  # On macOS/Linux


Install Dependencies

pip install -r requirements.txt


Configure Database
In app.py, update this line with your credentials:

app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://username:password@localhost:5432/dbname'


Set Secret Key (optional but recommended)

set SECRET_KEY="your_secret_key"


Run the Application

python app.py


App runs on http://127.0.0.1:5000

🧬 How It Works

Patient Login/Registration
Users create an account and select a role (doctor or patient).

Audio Transcription

The patient records audio using the dashboard.

Whisper converts the voice input into text.

Summarization (Ollama + LLaMA3)

The transcribed text is processed by the local LLaMA3 model.

The model extracts:

Main symptoms

Duration & onset

Medical history

Contextual notes

The AI adds a disclaimer automatically.

Database Storage

The transcription and summary are saved under the patient’s record.

Doctor View

Doctors can view summaries for each of their patients.

🧰 Example Output

Patient Input:

"I've been having a fever and cough for the last three days. I also feel body aches and fatigue."

AI-Generated Summary:

### Main Symptoms
- Fever
- Cough
- Body aches
- Fatigue

### Duration and Onset
- Symptoms started around three days ago.

### Symptom Details
- Not specified in detail.

### Reported Medical History
- Not mentioned.

### Other Context
- None.

***Disclaimer: This is an AI-generated summary, not a medical diagnosis. Please consult a medical professional for advice.***

🔒 Security & Privacy

Passwords are hashed using Werkzeug’s security module.

Role-based access ensures doctors and patients only access their respective data.

No sensitive health data leaves the system; all AI processing is local (Whisper + Ollama).

💡 Future Enhancements

Add multi-language transcription support.

Integrate EHR export and PDF download for summaries.

Add voice playback and visualization for doctors.

Use LLM fine-tuning for domain-specific accuracy.

👨‍💻 Contributors

Developer: Tushar Dayma
Institution: ISB&M Engineering College
Program: Infosys Springboard Internship
Tech Focus: AI & Machine Learning

🧾 License

This project is for educational and research purposes under the Infosys Springboard Internship program.
All AI model outputs are subject to the provided disclaimer.