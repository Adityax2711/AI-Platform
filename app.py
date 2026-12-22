import os
import tempfile
import time
import uuid
from flask import Flask, request, jsonify, render_template
from werkzeug.utils import secure_filename
import joblib

from services.resume_parser import (
    ResumeParseError,
    extract_resume_text,
    validate_pdf_signature,
)
from services.ai_extractor import (
    AIExtractionError,
    extract_candidate_information,
)

app = Flask(__name__)
MAX_RESUME_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
# Allow slight multipart/form-data overhead above the 5 MB file cap
app.config['MAX_CONTENT_LENGTH'] = MAX_RESUME_SIZE_BYTES + (256 * 1024)

# Ephemeral in-memory cache for recently extracted resume text (no permanent disk storage)
_EPHEMERAL_RESUME_CACHE = {}
_CACHE_TTL_SECONDS = 900  # 15 minutes
_CACHE_MAX_ITEMS = 20


def _prune_resume_cache():
    now = time.time()
    expired = [k for k, v in _EPHEMERAL_RESUME_CACHE.items() if now - v['created_at'] > _CACHE_TTL_SECONDS]
    for k in expired:
        _EPHEMERAL_RESUME_CACHE.pop(k, None)
    while len(_EPHEMERAL_RESUME_CACHE) > _CACHE_MAX_ITEMS:
        oldest_key = min(_EPHEMERAL_RESUME_CACHE, key=lambda k: _EPHEMERAL_RESUME_CACHE[k]['created_at'])
        _EPHEMERAL_RESUME_CACHE.pop(oldest_key, None)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

model  = joblib.load(os.path.join(BASE_DIR, 'hiring_model.pkl'))
le_edu = joblib.load(os.path.join(BASE_DIR, 'le_edu.pkl'))
le_role = joblib.load(os.path.join(BASE_DIR, 'le_role.pkl'))

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/predict', methods=['POST'])
def predict():
  
    data = request.json

    if not data:
        return jsonify({'error': 'No JSON data received'}), 400

    try:
        experience = float(data['experience'])
        salary     = float(data['salary'])
        projects   = float(data['projects'])
        ai_score   = float(data['ai_score'])
        education  = data['education']
        job_role   = data['job_role']

        if education not in le_edu.classes_:
            return jsonify({'error': f"Unknown education value '{education}'. "
                                     f"Valid options: {list(le_edu.classes_)}"}), 400

        if job_role not in le_role.classes_:
            return jsonify({'error': f"Unknown job role '{job_role}'. "
                                     f"Valid options: {list(le_role.classes_)}"}), 400

        education_encoded = le_edu.transform([education])[0]
        job_role_encoded  = le_role.transform([job_role])[0]

        features = [[experience, salary, projects, ai_score,
                     education_encoded, job_role_encoded]]

        prediction = model.predict(features)[0]
        result = "Hired" if prediction == 1 else "Rejected"

        return jsonify({'prediction': result})

    except KeyError as e:
        return jsonify({'error': f'Missing field: {e}'}), 400
    except ValueError as e:
        return jsonify({'error': f'Invalid value: {e}'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.errorhandler(413)
def handle_file_too_large(_error):
    return jsonify({
        'success': False,
        'error': 'File exceeds the maximum allowed size of 5 MB.'
    }), 413


@app.route('/api/resume/upload', methods=['POST'])
def upload_resume():
    """Validate an uploaded PDF resume, extract its text safely, and return JSON."""
    if 'resume' not in request.files:
        return jsonify({
            'success': False,
            'error': 'No PDF file was uploaded. Please attach a resume file.'
        }), 400

    uploaded_file = request.files['resume']
    raw_filename = (uploaded_file.filename or '').strip()

    if not raw_filename:
        return jsonify({
            'success': False,
            'error': 'No PDF file was selected. Please choose a valid PDF resume.'
        }), 400

    # Validate .pdf extension without trusting the uploaded filename
    if not raw_filename.lower().endswith('.pdf'):
        return jsonify({
            'success': False,
            'error': 'Invalid file format. Only PDF (.pdf) files are accepted.'
        }), 400

    safe_filename = secure_filename(raw_filename)
    if not safe_filename or not safe_filename.lower().endswith('.pdf'):
        safe_filename = 'resume.pdf'

    # Read up to MAX_RESUME_SIZE_BYTES + 1 to enforce the 5 MB limit safely
    file_bytes = uploaded_file.stream.read(MAX_RESUME_SIZE_BYTES + 1)

    if len(file_bytes) == 0:
        return jsonify({
            'success': False,
            'error': 'The uploaded PDF file is empty.'
        }), 400

    if len(file_bytes) > MAX_RESUME_SIZE_BYTES:
        return jsonify({
            'success': False,
            'error': 'File exceeds the maximum allowed size of 5 MB.'
        }), 413

    if not validate_pdf_signature(file_bytes[:5]):
        return jsonify({
            'success': False,
            'error': 'Invalid PDF file. The file signature does not match a valid PDF document.'
        }), 400

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(file_bytes)
            temp_path = tmp.name

        result = extract_resume_text(temp_path)

        _prune_resume_cache()
        resume_id = uuid.uuid4().hex
        _EPHEMERAL_RESUME_CACHE[resume_id] = {
            'text': result['extracted_text'],
            'created_at': time.time(),
        }

        return jsonify({
            'success': True,
            'resume_id': resume_id,
            'filename': safe_filename,
            'page_count': result['page_count'],
            'character_count': result['character_count'],
            'extracted_text': result['extracted_text'],
        }), 200

    except ResumeParseError as exc:
        return jsonify({
            'success': False,
            'error': exc.message
        }), exc.status_code
    except Exception:
        return jsonify({
            'success': False,
            'error': 'Unable to extract text from this PDF.'
        }), 500
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                pass


@app.route('/api/resume/analyze', methods=['POST'])
def analyze_resume():
    """Extract structured, Pydantic-validated candidate info from resume text via Gemini."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({
            'success': False,
            'error': 'Invalid request payload. Expected JSON with resume_text or resume_id.'
        }), 400

    resume_text = None
    resume_id = data.get('resume_id')
    if isinstance(resume_id, str) and resume_id.strip():
        _prune_resume_cache()
        cached = _EPHEMERAL_RESUME_CACHE.get(resume_id.strip())
        if cached:
            resume_text = cached['text']

    if resume_text is None and 'resume_text' in data:
        resume_text = data.get('resume_text')

    if resume_text is None:
        return jsonify({
            'success': False,
            'error': 'No resume text provided. Please extract a PDF resume first.'
        }), 400

    try:
        candidate_profile = extract_candidate_information(resume_text)
        return jsonify({
            'success': True,
            'candidate': candidate_profile,
        }), 200
    except AIExtractionError as exc:
        return jsonify({
            'success': False,
            'error': exc.message,
        }), exc.status_code
    except Exception:
        return jsonify({
            'success': False,
            'error': 'Unable to analyze resume at this time. Please try again.'
        }), 500


if __name__ == '__main__':
    app.run(debug=True)