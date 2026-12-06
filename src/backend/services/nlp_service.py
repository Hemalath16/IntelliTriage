
import re


# Prototype symptom vocabulary.
# This is for text extraction, not clinical diagnosis.

SYMPTOM_VOCABULARY = [
    "fever",
    "cough",
    "headache",
    "chest pain",
    "breathlessness",
    "shortness of breath",
    "vomiting",
    "nausea",
    "diarrhea",
    "abdominal pain",
    "stomach pain",
    "dizziness",
    "fatigue",
    "sore throat",
    "body pain",
    "back pain",
    "runny nose",
    "weakness"
]


def preprocess_symptom_text(text):

    if not isinstance(text, str):
        raise ValueError("Symptom description must be text.")

    cleaned_text = text.strip().lower()
    cleaned_text = re.sub(r"\s+", " ", cleaned_text)
    cleaned_text = re.sub(r"[^a-z0-9\s,.-]", "", cleaned_text)

    if not cleaned_text:
        raise ValueError("Symptom description cannot be empty.")

    return {
        "original_text": text,
        "processed_text": cleaned_text,
        "processing_status": "preprocessed"
    }


def extract_symptoms(text):
    """
    Extracts known symptom terms from patient text.

    This is dictionary-based prototype extraction.
    It does not establish a diagnosis or urgency level.
    """

    processed = preprocess_symptom_text(text)
    cleaned_text = processed["processed_text"]

    extracted = []

    for symptom in SYMPTOM_VOCABULARY:

        pattern = r"\b" + re.escape(symptom) + r"\b"

        if re.search(pattern, cleaned_text):
            normalized_name = symptom.replace("shortness of breath", "breathlessness")

            if normalized_name not in extracted:
                extracted.append(normalized_name)

    duration_pattern = (
        r"\b(?:for|since)\s+"
        r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
        r"\s+(days?|weeks?|months?|hours?)\b"
    )

    duration_match = re.search(duration_pattern, cleaned_text)

    duration = duration_match.group(0) if duration_match else None

    return {
        "original_text": text,
        "processed_text": cleaned_text,
        "extracted_symptoms": extracted,
        "symptom_count": len(extracted),
        "detected_duration": duration,
        "extraction_status": (
            "completed" if extracted else "no_known_symptoms_found"
        ),
        "note": (
            "Prototype dictionary-based symptom extraction. "
            "Clinical interpretation requires further validation."
        )
    }
