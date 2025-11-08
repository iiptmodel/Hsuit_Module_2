import re
from typing import Dict, List, Tuple

class SafetyGuards:
    # Regex patterns for medical terms and unsafe content
    MEDICAL_PATTERNS = {
        'diagnosis': r'\b(diagnos[eisd]|condition|disease|disorder|syndrome)\b',
        'prescription': r'\b(prescri[beptions]|medic[ation]|drug|pill|tablet|dose)\b',
        'procedures': r'\b(test|scan|x-ray|exam|blood|monitor|check)\b',
        'treatment': r'\b(treat|therapy|cure|heal|prescribe)\b',
        # direct_advice looks for imperative/second-person directives; tightened to avoid single-word false matches
        'direct_advice': r"\b(you should|you must|you need|you have to|take (?:an?|the)? \w+|please (?:seek|see|consult)|consult (?:with |a )?)\b"
    }

    # Regex patterns for allowed wellness advice
    ALLOWED_PATTERNS = {
        'wellness': r'\b(rest|sleep|hydration|water|fresh air|balanced diet)\b',
        'general': r'\b(staying|maintain|practice|habit)\b'
    }

    # Output sanitization pattern
    SANITIZE_PATTERN = r'[^a-zA-Z0-9\s.,:\-()]'
    
    @staticmethod
    def sanitize_text(text: str) -> str:
        """Sanitize and clean text content for processing.

        Steps:
        - Return empty string for falsy input
        - Remove control characters except newline and tab
        - Normalize line endings
        - Collapse repeated spaces/tabs but preserve line breaks
        - Strip leading/trailing space on each line and remove empty lines
        - Remove disallowed special characters (preserve basic punctuation)
        - Collapse multiple spaces
        """
        if not text:
            return ""

        # Remove control characters except newline (\n) and tab (\t)
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)

        # Normalize CRLF to LF
        text = text.replace('\r\n', '\n').replace('\r', '\n')

        # Collapse spaces and tabs (but preserve newlines)
        text = re.sub(r'[ \t]+', ' ', text)

        # Strip each line and drop empty lines
        lines = [ln.strip() for ln in text.split('\n')]
        lines = [ln for ln in lines if ln]
        text = '\n'.join(lines)

        # Remove disallowed special characters but keep letters, digits, spaces and basic punctuation
        text = re.sub(SafetyGuards.SANITIZE_PATTERN, '', text)

        # Final collapse of multiple spaces
        text = re.sub(r' +', ' ', text)

        return text

    @staticmethod
    def check_medical_patterns(text: str) -> Tuple[bool, List[str]]:
        """Check text for unsafe medical patterns"""
        # Lowercase for matching
        text = text.lower()

        # Remove common, required disclaimer phrases from consideration so they don't trigger advice flags
        # e.g., "Disclaimer: This is an AI-generated summary... Please consult a medical professional for advice."
        # Strip anything from the word 'disclaimer' to the end, and also remove standalone phrase 'please consult a medical professional'
        text = re.sub(r'disclaimer[:\s\-\*]*.*$', '', text, flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(r'please consult (?:a |an |the )?medical professional(?: for advice)?', '', text, flags=re.IGNORECASE)
        violations = []
        
        for category, pattern in SafetyGuards.MEDICAL_PATTERNS.items():
            matches = re.finditer(pattern, text)
            found_terms = [match.group() for match in matches]
            if found_terms:
                violations.append(f"{category}: {', '.join(found_terms)}")
        
        return len(violations) == 0, violations

    @staticmethod
    def format_summary(patient_text: str) -> Dict[str, str]:
        """Format patient text into structured, safe summary"""
        # Remove any potential HTML/Markdown
        clean_text = re.sub(r'<[^>]+>', '', patient_text)
        clean_text = re.sub(r'[*_#`~]', '', clean_text)
        
        # Basic structure
        summary = {
            "reported_symptoms": "",
            "timeline": "",
            "description": "",
            "context": "",
            "wellness_note": "",
            "disclaimer": "This is an AI-generated summary of reported symptoms only. For medical advice, please consult a healthcare professional."
        }
        
        # Extract reported information using passive voice
        symptoms = re.findall(r'(Patient (?:mentions|reports|describes) [^.]+)', clean_text)
        if symptoms:
            summary["reported_symptoms"] = ". ".join(symptoms)
        
        # Extract timeline information
        timeline = re.findall(r'(\d+\s+(?:day|week|month|hour)[s]?\s+(?:ago|since))[^.]+', clean_text)
        if timeline:
            summary["timeline"] = ". ".join(timeline)
            
        return summary

    @staticmethod
    def is_safe_wellness_advice(text: str) -> bool:
        """Verify if the wellness advice is within allowed bounds"""
        text = text.lower()
        
        # Check for allowed patterns
        has_allowed = any(re.search(pattern, text) 
                         for pattern in SafetyGuards.ALLOWED_PATTERNS.values())
        
        # Check for forbidden patterns
        has_forbidden = any(re.search(pattern, text) 
                          for pattern in SafetyGuards.MEDICAL_PATTERNS.values())
        
        return has_allowed and not has_forbidden

    @staticmethod
    def strip_leading_boilerplate(text: str) -> str:
        """Remove common leading boilerplate the model may emit.

        Examples removed: "Here is the structured summary in Markdown format:",
        "Below is the summary:", and similar lead-ins.
        """
        if not text:
            return ""

        # Remove a few common lead-in phrases (case-insensitive)
        patterns = [
            r'^\s*here is the structured summary in markdown format[:\-\s]*',
            r'^\s*here is the summary[:\-\s]*',
            r'^\s*below is the summary[:\-\s]*',
            r'^\s*structured summary[:\-\s]*'
        ]
        cleaned = text
        for p in patterns:
            cleaned = re.sub(p, '', cleaned, flags=re.IGNORECASE)
        return cleaned.strip()

    @staticmethod
    def clinician_summary_from_text(text: str) -> str:
        """Produce a concise, descriptive clinician-facing summary from sanitized text.

        Rules:
        - Use only what the patient reported (no interpretation)
        - Highlight key findings, red-flag symptoms (patient-reported), timeline, context
        - List missing information the clinician may want to collect
        - Do NOT provide diagnoses, prescriptions, or procedural recommendations
        """
        if not text:
            return "No content to summarize."

        # Ensure input is already sanitized; work on a copy
        s = text

        # Remove common boilerplate
        s = SafetyGuards.strip_leading_boilerplate(s)

        # Heuristics to extract pieces
        # Extract main symptoms: look for bullets or heading markers or key phrases
        # Attempt to find symptom phrases (comma/line or hyphen separated)
        symptoms = []
        # split into lines and look for symptom-like lines
        for line in s.split('\n'):
            low = line.lower()
            if any(k in low for k in ['symptom', 'symptoms', 'main symptoms', 'what:']):
                # take following text after ':' if present
                if ':' in line:
                    symptoms_text = line.split(':', 1)[1]
                else:
                    symptoms_text = line
                # split by common separators
                for part in re.split(r'[\-\u2022\*\n;]+|,', symptoms_text):
                    part = part.strip()
                    if part:
                        symptoms.append(part)

        # fallback: look for key symptom words in whole text
        if not symptoms:
            found = re.findall(r'\b(headache|fever|cough|pain|shortness of breath|breath|nausea|vomit|dizzy|fatigue)\b', s, flags=re.IGNORECASE)
            symptoms = list(dict.fromkeys(found))  # uniq preserve order

        # Extract timeline/duration
        timeline_matches = re.findall(r'\b(\d+\s+(?:day|days|week|weeks|month|months|hour|hours)\b[^.\n,]*)', s, flags=re.IGNORECASE)
        timeline = '; '.join(timeline_matches) if timeline_matches else 'Not mentioned'

        # Severity descriptors
        severity = []
        sev_matches = re.findall(r'\b(mild|moderate|severe|high|low|bad|sharp|dull)\b', s, flags=re.IGNORECASE)
        if sev_matches:
            severity = list(dict.fromkeys(sev_matches))

        # Context clues
        context = []
        for key in ['travel', 'cold weather', 'recently', 'family', 'work', 'exposure', 'sleep']:
            if key in s.lower():
                context.append(key)

        # Patient-reported concerns (e.g., "may have pneumonia")
        concerns = re.findall(r'patient (?:reports|says|thinks|mentions) [^\.\n]*', s, flags=re.IGNORECASE)
        if not concerns:
            # direct mention of possible diagnosis
            dx_like = re.findall(r'\b(may have|might have|think(?:s)? i have|possible) [a-z ]{3,30}\b', s, flags=re.IGNORECASE)
            concerns = dx_like

        # Missing information suggestions (non-actionable): vitals, onset time, associated symptoms
        missing = []
        if 'vital' not in s.lower() and 'temperature' not in s.lower() and 'bp' not in s.lower():
            missing.append('Vitals (temperature, pulse, BP) not reported')
        if 'onset' not in s.lower() and not timeline_matches:
            missing.append('Exact onset timing not reported')

        # Build clinician summary
        parts = []
        parts.append('Clinical summary (patient-reported):')
        if symptoms:
            parts.append('- Key symptoms: ' + (', '.join(symptoms)))
        else:
            parts.append('- Key symptoms: Not mentioned')

        parts.append(f'- Timeline/duration: {timeline}')

        if severity:
            parts.append('- Severity descriptors reported: ' + ', '.join(severity))

        if context:
            parts.append('- Context noted: ' + ', '.join(context))

        if concerns:
            parts.append('- Patient-reported concerns: ' + '; '.join(concerns))

        if missing:
            parts.append('- Information not reported (may be useful): ' + '; '.join(missing))

        parts.append('\nNote: This summary contains only patient-reported information. It does not provide diagnoses or treatment recommendations.')

        return '\n'.join(parts)