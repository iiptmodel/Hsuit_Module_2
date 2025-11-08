from safety_utils import SafetyGuards

sample = """**Main Symptoms** * Cough * High fever * Sharp pain when breathing **Duration and Onset** * Symptoms started 3 days ago * Duration: Not mentioned (symptoms have lasted for 3 days) **Symptom Details** * The cough is described as "bad" * Fever is considered "high" * Sharp pain occurs when breathing **Reported Medical History** * None mentioned **Other Context** * Patient thinks they may have pneumonia * Request for diagnosis and treatment information ***Disclaimer: This is an AI-generated summary, not a medical diagnosis. Please consult a medical professional for advice.***"""

print('Original:\n', sample)
print('\nSanitized (flat):\n')
flat = SafetyGuards.sanitize_text(sample)
print(flat)
print('\nClinician summary:\n')
print(SafetyGuards.clinician_summary_from_text(flat))

# Additional check: ensure the raw patient transcription does not trigger advice flags
orig_transcription = """Hello, I've had a really bad cough and a high fever for three days. It's a sharp pain when I breathe. I think I have pneumonia"""
ok, violations = SafetyGuards.check_medical_patterns(orig_transcription)
print('\nOriginal transcription safety check:', ok, violations)
