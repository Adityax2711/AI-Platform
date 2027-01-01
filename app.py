import os
import tempfile
import time
import uuid
from flask import Flask, Response, request, jsonify, render_template, session
from pydantic import ValidationError
from werkzeug.utils import secure_filename
import joblib

from services.resume_parser import (
    ResumeParseError,
    extract_resume_text,
    validate_pdf_signature,
)
from services.ai_provider import AIProviderError, transcribe_audio
from services.ai_extractor import (
    AIExtractionError,
    extract_candidate_information,
)
from services.candidate_schema import (
    ApprovedResumePayload,
    CandidateProfile,
    JobDescriptionProfile,
)
from services.job_description_analyzer import (
    MAX_JD_LENGTH,
    MIN_JD_LENGTH,
    analyze_job_description,
)
from services.resume_matcher import match_resume_to_job, run_full_job_match
from services.resume_optimizer import generate_resume_improvements
from services.resume_pdf_generator import generate_resume_pdf
from services.interview_schema import InterviewConfig
from services.interview_prep import generate_interview_preparation
from services.interview_engine import (
    InterviewSessionError,
    end_interview_session,
    generate_follow_up_question,
    get_interview_history,
    get_interview_report,
    start_interview_session,
    submit_interview_answer,
)
from services.interview_store import get_stable_secret_key
from services.interview_report_pdf import generate_interview_report_pdf
from services.elevenlabs_tts import ElevenLabsTTSError, is_elevenlabs_configured, synthesize_speech
from services.skill_benchmark_service import (
    BenchmarkError,
    get_role_benchmark_overview,
    get_role_seniority_benchmark,
    list_supported_roles,
)
from services.skill_extraction_service import (
    SkillExtractionError,
    extract_and_map_resume_skills,
    get_candidate_skill_profile,
    get_extraction_by_id,
    list_owner_extractions,
)
from services.skill_gap_analysis_service import (
    GapAnalysisError,
    get_analysis_by_id,
    list_candidate_analyses,
    run_skill_gap_analysis,
)

app = Flask(__name__)
app.secret_key = get_stable_secret_key()
MAX_RESUME_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
# Allow slight multipart/form-data overhead above the 5 MB file cap
app.config['MAX_CONTENT_LENGTH'] = MAX_RESUME_SIZE_BYTES + (256 * 1024)

# Ephemeral in-memory cache for recently extracted resume text (no permanent disk storage)
_EPHEMERAL_RESUME_CACHE = {}
_CACHE_TTL_SECONDS = 900  # 15 minutes
_CACHE_MAX_ITEMS = 20


def _get_session_owner_id() -> str:
    owner_id = session.get('hireai_owner_id')
    if not owner_id:
        owner_id = uuid.uuid4().hex
        session['hireai_owner_id'] = owner_id
    return owner_id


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
            'filename': safe_filename,
            'page_count': result['page_count'],
            'owner_id': _get_session_owner_id(),
            'candidate': None,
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
    """Extract structured candidate info and optionally run JD analysis & explainable matching."""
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

    job_title = data.get('job_title')
    job_description = data.get('job_description')
    require_jd = bool(data.get('require_job_description', False))

    has_jd = isinstance(job_description, str) and bool(job_description.strip())
    if require_jd and not has_jd:
        return jsonify({
            'success': False,
            'error': 'Please provide a target job description to run job-match analysis.'
        }), 400

    try:
        candidate_profile = extract_candidate_information(resume_text)
        response_payload = {
            'success': True,
            'candidate': candidate_profile,
        }

        if has_jd:
            job_analysis = analyze_job_description(
                job_description=job_description,
                job_title=job_title if isinstance(job_title, str) else None,
            )
            match_analysis = match_resume_to_job(
                candidate=candidate_profile,
                job_profile=job_analysis,
                resume_text=resume_text if isinstance(resume_text, str) else '',
            )
            response_payload['job_analysis'] = job_analysis
            response_payload['match_analysis'] = match_analysis

        return jsonify(response_payload), 200
    except (AIExtractionError, AIProviderError) as exc:
        return jsonify({
            'success': False,
            'error': exc.message,
        }), exc.status_code
    except Exception:
        return jsonify({
            'success': False,
            'error': 'Unable to analyze resume at this time. Please try again.'
        }), 500


@app.route('/api/resume/improve', methods=['POST'])
def improve_resume():
    """Generate grounded, candidate-reviewable AI resume improvement suggestions."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({
            'success': False,
            'error': 'Invalid request payload. Expected JSON.'
        }), 400

    raw_candidate = data.get('candidate')
    raw_job = data.get('job_analysis')
    raw_match = data.get('match_analysis') or {}

    if not isinstance(raw_candidate, dict) or not isinstance(raw_job, dict):
        return jsonify({
            'success': False,
            'error': 'Both analyzed candidate profile and job description analysis are required.'
        }), 400

    try:
        validated_candidate = CandidateProfile.model_validate(raw_candidate).model_dump()
        validated_job = JobDescriptionProfile.model_validate(raw_job).model_dump()
    except ValidationError:
        return jsonify({
            'success': False,
            'error': 'Submitted candidate or job profile failed schema validation.'
        }), 400

    resume_text = data.get('resume_text') if isinstance(data.get('resume_text'), str) else ''
    resume_id = data.get('resume_id')
    if not resume_text and isinstance(resume_id, str) and resume_id.strip():
        _prune_resume_cache()
        cached = _EPHEMERAL_RESUME_CACHE.get(resume_id.strip())
        if cached:
            resume_text = cached['text']

    try:
        optimization = generate_resume_improvements(
            candidate_profile=validated_candidate,
            job_profile=validated_job,
            match_analysis=raw_match if isinstance(raw_match, dict) else {},
            resume_text=resume_text,
        )
        return jsonify({
            'success': True,
            'optimization': optimization,
        }), 200
    except AIProviderError as exc:
        return jsonify({
            'success': False,
            'error': exc.message,
        }), exc.status_code
    except Exception:
        return jsonify({
            'success': False,
            'error': 'Unable to generate resume improvements right now. Please try again.'
        }), 500


@app.route('/api/resume/generate-pdf', methods=['POST'])
def generate_resume_pdf_endpoint():
    """Validate candidate-approved resume content and return a formatted ReportLab PDF."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({
            'success': False,
            'error': 'Invalid request payload. Expected JSON resume data.'
        }), 400

    resume_obj = data.get('resume') if isinstance(data.get('resume'), dict) else data
    payload = dict(resume_obj)
    if 'template' in data and isinstance(data['template'], str):
        payload['template'] = data['template']

    mode = (data.get('mode') or request.args.get('mode') or 'download').strip().lower()

    try:
        validated = ApprovedResumePayload.model_validate(payload)
        pdf_bytes = generate_resume_pdf(validated.model_dump())
    except ValidationError:
        return jsonify({
            'success': False,
            'error': 'Resume data is invalid. Please review your edited fields and try again.'
        }), 400
    except Exception:
        return jsonify({
            'success': False,
            'error': 'Unable to generate PDF resume at this time.'
        }), 500

    base_name = secure_filename(validated.candidate_name or 'optimized_resume') or 'optimized_resume'
    template_slug = validated.template or 'modern'
    filename = f"{base_name}_{template_slug}_resume.pdf"
    disposition = 'inline' if mode == 'preview' else 'attachment'

    return Response(
        pdf_bytes,
        status=200,
        mimetype='application/pdf',
        headers={
            'Content-Disposition': f'{disposition}; filename="{filename}"',
            'Cache-Control': 'no-store',
        },
    )


@app.route('/api/resume/match', methods=['POST'])
def match_resume_endpoint():
    """Compare a server-side uploaded resume against a target job description.

    Never trusts arbitrary candidate profile objects supplied by the browser;
    always resolves resume text from the server-side resume_id cache (with
    stateless resume_text fallback only when no invalid resume_id was given).
    """
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({
            'success': False,
            'error': 'Invalid request payload. Expected JSON with resume_id and job_description.'
        }), 400

    job_description = data.get('job_description')
    job_title = data.get('job_title') if isinstance(data.get('job_title'), str) else None

    if not isinstance(job_description, str) or not job_description.strip():
        return jsonify({
            'success': False,
            'error': 'Job description is required. Please paste a target job description.'
        }), 400

    cleaned_jd = job_description.strip()
    if len(cleaned_jd) < MIN_JD_LENGTH:
        return jsonify({
            'success': False,
            'error': 'Job description is too short. Please paste at least a few sentences of role requirements.'
        }), 400

    if len(cleaned_jd) > MAX_JD_LENGTH:
        return jsonify({
            'success': False,
            'error': f'Job description exceeds the maximum allowed length of {MAX_JD_LENGTH:,} characters.'
        }), 413

    resume_id = data.get('resume_id')
    fallback_text = data.get('resume_text') if isinstance(data.get('resume_text'), str) and data.get('resume_text').strip() else None

    cached_entry = None
    resume_text = None
    filename = None
    current_owner = _get_session_owner_id()

    if isinstance(resume_id, str) and resume_id.strip():
        _prune_resume_cache()
        cached_entry = _EPHEMERAL_RESUME_CACHE.get(resume_id.strip())
        if cached_entry:
            if cached_entry.get('owner_id') and cached_entry.get('owner_id') != current_owner:
                return jsonify({
                    'success': False,
                    'error': 'Unauthorized resume reference. Please upload your own resume PDF.'
                }), 403
            resume_text = cached_entry['text']
            filename = cached_entry.get('filename')
        elif fallback_text:
            # Stateless serverless fallback (e.g. Vercel multi-instance) when raw extracted text is also present
            resume_text = fallback_text
        else:
            return jsonify({
                'success': False,
                'error': 'Invalid or expired resume reference. Please upload your resume PDF again.'
            }), 404
    elif fallback_text:
        resume_text = fallback_text
    else:
        return jsonify({
            'success': False,
            'error': 'No uploaded resume selected. Please upload a PDF resume first.'
        }), 400

    try:
        # Reuse cached server-side candidate extraction when available
        if cached_entry and cached_entry.get('candidate'):
            candidate_profile = cached_entry['candidate']
        else:
            candidate_profile = extract_candidate_information(resume_text)
            if cached_entry is not None:
                cached_entry['candidate'] = candidate_profile

        job_profile = analyze_job_description(
            job_description=job_description,
            job_title=job_title,
        )

        match_result = run_full_job_match(
            candidate=candidate_profile,
            job_profile=job_profile,
            resume_text=resume_text,
            include_ai_explanation=True,
        )

        return jsonify({
            'success': True,
            'filename': filename,
            'candidate': candidate_profile,
            **match_result,
        }), 200

    except (AIExtractionError, AIProviderError) as exc:
        return jsonify({
            'success': False,
            'error': exc.message,
        }), exc.status_code
    except Exception:
        return jsonify({
            'success': False,
            'error': 'Unable to complete job description matching right now. Please try again.'
        }), 500


def _resolve_authorized_candidate_for_interview(resume_id: str | None, owner_id: str):
    """Safely look up an already-uploaded resume belonging to owner_id without trusting browser profiles."""
    if not isinstance(resume_id, str) or not resume_id.strip():
        return None
    _prune_resume_cache()
    cached = _EPHEMERAL_RESUME_CACHE.get(resume_id.strip())
    if not cached:
        return None
    if cached.get('owner_id') and cached.get('owner_id') != owner_id:
        raise InterviewSessionError('Unauthorized resume reference.', status_code=403)
    if cached.get('candidate'):
        return cached['candidate']
    try:
        profile = extract_candidate_information(cached['text'])
        cached['candidate'] = profile
        return profile
    except Exception:
        return None


@app.route('/api/interview/prepare', methods=['POST'])
def interview_prepare_endpoint():
    """Generate role-specific interview preparation questions, model answers & project deep-dives."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'success': False, 'error': 'Invalid JSON payload.'}), 400

    try:
        config = InterviewConfig.model_validate(data)
    except ValidationError:
        return jsonify({'success': False, 'error': 'Invalid interview configuration parameters.'}), 400

    owner_id = _get_session_owner_id()
    try:
        candidate_profile = _resolve_authorized_candidate_for_interview(config.resume_id, owner_id)
        prep = generate_interview_preparation(config, candidate_profile=candidate_profile)
        return jsonify({'success': True, 'preparation': prep}), 200
    except InterviewSessionError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code
    except AIProviderError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to generate interview preparation right now.'}), 500


@app.route('/api/interview/start', methods=['POST'])
def interview_start_endpoint():
    """Start a new server-side AI mock interview session and return opening welcome + Q1."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'success': False, 'error': 'Invalid JSON payload.'}), 400

    try:
        config = InterviewConfig.model_validate(data)
    except ValidationError:
        return jsonify({'success': False, 'error': 'Invalid mock interview configuration.'}), 400

    owner_id = _get_session_owner_id()
    try:
        candidate_profile = _resolve_authorized_candidate_for_interview(config.resume_id, owner_id)
        started = start_interview_session(config, owner_id=owner_id, candidate_profile=candidate_profile)
        return jsonify({'success': True, **started}), 200
    except InterviewSessionError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code
    except AIProviderError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to start mock interview right now.'}), 500


@app.route('/api/interview/answer', methods=['POST'])
def interview_answer_endpoint():
    """Evaluate a candidate answer on the 1-5 rubric and return the interviewer's next turn."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'success': False, 'error': 'Invalid JSON payload.'}), 400

    session_id = data.get('session_id')
    answer_text = data.get('answer')
    session_token = data.get('session_token') if isinstance(data.get('session_token'), str) else None
    if not isinstance(session_id, str) or not session_id.strip():
        return jsonify({'success': False, 'error': 'session_id is required.'}), 400

    owner_id = _get_session_owner_id()
    try:
        turn_resp = submit_interview_answer(
            session_id.strip(),
            owner_id=owner_id,
            answer_text=answer_text,
            session_token=session_token,
        )
        return jsonify({'success': True, **turn_resp}), 200
    except InterviewSessionError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code
    except AIProviderError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to evaluate answer right now. Your transcript is preserved.'}), 500


@app.route('/api/interview/follow-up', methods=['POST'])
def interview_followup_endpoint():
    """Request an explicit deeper follow-up question for an active interview session."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'success': False, 'error': 'Invalid JSON payload.'}), 400

    session_id = data.get('session_id')
    focus_hint = data.get('focus_hint') if isinstance(data.get('focus_hint'), str) else None
    session_token = data.get('session_token') if isinstance(data.get('session_token'), str) else None
    if not isinstance(session_id, str) or not session_id.strip():
        return jsonify({'success': False, 'error': 'session_id is required.'}), 400

    owner_id = _get_session_owner_id()
    try:
        fu = generate_follow_up_question(
            session_id.strip(),
            owner_id=owner_id,
            focus_hint=focus_hint,
            session_token=session_token,
        )
        return jsonify({'success': True, **fu}), 200
    except InterviewSessionError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code
    except AIProviderError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to generate follow-up question.'}), 500


@app.route('/api/interview/end', methods=['POST'])
def interview_end_endpoint():
    """End an active mock interview session and return the deterministic + AI performance report."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'success': False, 'error': 'Invalid JSON payload.'}), 400

    session_id = data.get('session_id')
    session_token = data.get('session_token') if isinstance(data.get('session_token'), str) else None
    if not isinstance(session_id, str) or not session_id.strip():
        return jsonify({'success': False, 'error': 'session_id is required.'}), 400

    owner_id = _get_session_owner_id()
    try:
        report = end_interview_session(session_id.strip(), owner_id=owner_id, session_token=session_token)
        return jsonify({'success': True, 'report': report}), 200
    except InterviewSessionError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to finalize interview report.'}), 500


@app.route('/api/interview/history', methods=['GET'])
def interview_history_endpoint():
    """Return completed interview sessions belonging strictly to the current session owner."""
    owner_id = _get_session_owner_id()
    return jsonify({'success': True, 'history': get_interview_history(owner_id)}), 200


@app.route('/api/interview/report/<session_id>', methods=['GET'])
def interview_report_endpoint(session_id):
    """Retrieve a specific completed interview report with strict owner verification."""
    owner_id = _get_session_owner_id()
    try:
        report = get_interview_report(session_id.strip(), owner_id=owner_id)
        return jsonify({'success': True, 'report': report}), 200
    except InterviewSessionError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code


@app.route('/api/interview/transcribe', methods=['POST'])
def interview_transcribe_endpoint():
    """Transcribe recorded microphone audio via Groq Whisper (or Gemini fallback) for Brave/Firefox/network-restricted browsers."""
    if 'audio' not in request.files:
        return jsonify({'success': False, 'error': 'No audio recording received.'}), 400

    audio_file = request.files['audio']
    audio_bytes = audio_file.stream.read(MAX_RESUME_SIZE_BYTES + 1)
    if not audio_bytes:
        return jsonify({'success': False, 'error': 'Recorded audio is empty. Please speak clearly and try again.'}), 400
    if len(audio_bytes) > MAX_RESUME_SIZE_BYTES:
        return jsonify({'success': False, 'error': 'Audio clip is too large (max 5 MB).'}), 413

    raw_name = secure_filename(audio_file.filename or 'answer.webm') or 'answer.webm'
    mime_type = (audio_file.mimetype or 'audio/webm').split(';')[0].strip()

    try:
        transcript = transcribe_audio(audio_bytes, filename=raw_name, mime_type=mime_type)
        return jsonify({'success': True, 'transcript': transcript}), 200
    except AIProviderError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to transcribe audio right now. Please type your answer below.'}), 500


@app.route('/api/interview/tts', methods=['POST'])
def interview_tts_endpoint():
    """Synthesize AI interviewer speech server-side via ElevenLabs without exposing API keys."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get('text'), str) or not data['text'].strip():
        return jsonify({
            'success': False,
            'error': 'Text is required for speech synthesis.',
            'error_code': 'empty_text',
            'fallback': True,
        }), 400

    try:
        audio_bytes, mime_type = synthesize_speech(data['text'])
        return Response(
            audio_bytes,
            status=200,
            mimetype=mime_type,
            headers={
                'Cache-Control': 'no-store',
                'X-HireAI-TTS-Provider': 'elevenlabs',
            },
        )
    except ElevenLabsTTSError as exc:
        return jsonify({
            'success': False,
            'error': exc.message,
            'error_code': exc.error_code,
            'fallback': True,
        }), exc.status_code
    except Exception:
        return jsonify({
            'success': False,
            'error': 'Voice synthesis temporarily unavailable.',
            'error_code': 'internal_error',
            'fallback': True,
        }), 502


@app.route('/api/interview/report/<session_id>/pdf', methods=['GET', 'POST'])
def interview_report_pdf_endpoint(session_id):
    """Export an authorized interview report and 1-5 rubric scorecard as a ReportLab PDF."""
    owner_id = _get_session_owner_id()
    session_token = None
    if request.method == 'POST':
        body = request.get_json(silent=True) or {}
        if isinstance(body, dict) and isinstance(body.get('session_token'), str):
            session_token = body.get('session_token')
    try:
        report = get_interview_report(session_id.strip(), owner_id=owner_id, session_token=session_token)
        pdf_bytes = generate_interview_report_pdf(report)
    except InterviewSessionError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to export interview report PDF.'}), 500

    safe_role = secure_filename(report.get('role') or 'interview') or 'interview'
    return Response(
        pdf_bytes,
        status=200,
        mimetype='application/pdf',
        headers={
            'Content-Disposition': f'attachment; filename="HireAI_{safe_role}_Interview_Report.pdf"',
            'Cache-Control': 'no-store',
        },
    )


@app.route('/api/skill-gap/roles', methods=['GET'])
def skill_gap_roles_endpoint():
    """Return supported job roles and competency taxonomy metadata for Skill Gap Phase 1."""
    try:
        payload = list_supported_roles()
        return jsonify({'success': True, **payload}), 200
    except BenchmarkError as exc:
        return jsonify({'success': False, 'error': exc.message, 'error_code': exc.error_code}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to load supported competency roles.'}), 500


@app.route('/api/skill-gap/benchmarks/<role_id>', methods=['GET'])
def skill_gap_role_overview_endpoint(role_id):
    """Return available seniority benchmark summaries for a specific job role."""
    try:
        overview = get_role_benchmark_overview(role_id)
        return jsonify({'success': True, **overview}), 200
    except BenchmarkError as exc:
        return jsonify({'success': False, 'error': exc.message, 'error_code': exc.error_code}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to load role benchmark overview.'}), 500


@app.route('/api/skill-gap/benchmarks/<role_id>/<path:seniority>', methods=['GET'])
def skill_gap_role_seniority_endpoint(role_id, seniority):
    """Return normalized role competency benchmark for the selected role and seniority."""
    skill_category = request.args.get('category') or None
    skill_type = request.args.get('skill_type') or None
    try:
        benchmark = get_role_seniority_benchmark(
            role_id,
            seniority,
            skill_category=skill_category,
            skill_type=skill_type,
        )
        return jsonify({'success': True, **benchmark}), 200
    except BenchmarkError as exc:
        return jsonify({'success': False, 'error': exc.message, 'error_code': exc.error_code}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to load competency benchmark.'}), 500


@app.route('/api/skill-gap/extract', methods=['POST'])
def skill_gap_extract_endpoint():
    """Phase 2: Extract skills & grounded resume evidence, mapped conservatively to Phase 1 taxonomy."""
    owner_id = _get_session_owner_id()
    resume_text = None
    resume_id = None
    candidate_id = None
    source_filename = None
    page_count = None
    temp_path = None

    try:
        if request.content_type and 'multipart/form-data' in request.content_type.lower():
            if 'resume' not in request.files:
                return jsonify({'success': False, 'error': 'No PDF file was uploaded.'}), 400
            uploaded_file = request.files['resume']
            raw_filename = (uploaded_file.filename or '').strip()
            if not raw_filename or not raw_filename.lower().endswith('.pdf'):
                return jsonify({'success': False, 'error': 'Invalid file format. Only PDF (.pdf) files are accepted.'}), 400

            safe_filename = secure_filename(raw_filename) or 'resume.pdf'
            if not safe_filename.lower().endswith('.pdf'):
                safe_filename = 'resume.pdf'

            file_bytes = uploaded_file.stream.read(MAX_RESUME_SIZE_BYTES + 1)
            if not file_bytes:
                return jsonify({'success': False, 'error': 'The uploaded PDF file is empty.'}), 400
            if len(file_bytes) > MAX_RESUME_SIZE_BYTES:
                return jsonify({'success': False, 'error': 'File exceeds the maximum allowed size of 5 MB.'}), 413
            if not validate_pdf_signature(file_bytes[:5]):
                return jsonify({'success': False, 'error': 'Invalid PDF file signature.'}), 400

            with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
                tmp.write(file_bytes)
                temp_path = tmp.name

            parsed = extract_resume_text(temp_path)
            _prune_resume_cache()
            resume_id = uuid.uuid4().hex
            _EPHEMERAL_RESUME_CACHE[resume_id] = {
                'text': parsed['extracted_text'],
                'filename': safe_filename,
                'page_count': parsed['page_count'],
                'owner_id': owner_id,
                'candidate': None,
                'created_at': time.time(),
            }
            resume_text = parsed['extracted_text']
            source_filename = safe_filename
            page_count = parsed['page_count']
            candidate_id = (request.form.get('candidate_id') or '').strip() or None
        else:
            data = request.get_json(silent=True)
            if not isinstance(data, dict):
                return jsonify({'success': False, 'error': 'Expected JSON payload with resume_id or multipart PDF upload.'}), 400
            candidate_id = data.get('candidate_id') if isinstance(data.get('candidate_id'), str) else None
            raw_rid = data.get('resume_id')
            if isinstance(raw_rid, str) and raw_rid.strip():
                _prune_resume_cache()
                cached = _EPHEMERAL_RESUME_CACHE.get(raw_rid.strip())
                if not cached:
                    return jsonify({'success': False, 'error': 'Resume reference was not found or expired. Please upload the PDF again.'}), 404
                if cached.get('owner_id') != owner_id:
                    return jsonify({'success': False, 'error': 'Unauthorized access to resume reference.'}), 403
                resume_id = raw_rid.strip()
                resume_text = cached['text']
                source_filename = cached.get('filename')
                page_count = cached.get('page_count')
            elif isinstance(data.get('resume_text'), str) and data.get('resume_text').strip():
                resume_text = data['resume_text']
                source_filename = None
                page_count = None
            else:
                return jsonify({'success': False, 'error': 'Provide a valid resume_id or upload a PDF resume.'}), 400

        profile = extract_and_map_resume_skills(
            resume_text=resume_text,
            owner_id=owner_id,
            resume_id=resume_id,
            candidate_id=candidate_id,
            source_filename=source_filename,
            page_count=page_count,
        )
        summary = profile['extraction_summary']
        return jsonify({
            'success': True,
            'extraction_id': profile['extraction_id'],
            'extraction_status': profile['extraction_status'],
            'candidate_id': profile['candidate_id'],
            'resume_id': profile.get('resume_id'),
            'extracted_skill_count': summary['extracted_skill_count'],
            'unmatched_skill_count': summary['unmatched_skill_count'],
            'extraction_summary': summary,
            'profile': profile,
        }), 200
    except ResumeParseError as exc:
        return jsonify({'success': False, 'error': exc.message}), exc.status_code
    except SkillExtractionError as exc:
        return jsonify({'success': False, 'error': exc.message, 'error_code': exc.error_code}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to extract resume skills right now.'}), 500
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                pass


@app.route('/api/skill-gap/extractions', methods=['GET'])
def skill_gap_list_extractions_endpoint():
    """Return recent Phase 2 extraction summaries belonging strictly to the current session owner."""
    owner_id = _get_session_owner_id()
    try:
        items = list_owner_extractions(owner_id=owner_id)
        return jsonify({'success': True, 'extractions': items}), 200
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to load skill extraction history.'}), 500


@app.route('/api/skill-gap/extractions/<extraction_id>', methods=['GET'])
def skill_gap_get_extraction_endpoint(extraction_id):
    """Retrieve a specific owner-authorized Phase 2 skill extraction profile."""
    owner_id = _get_session_owner_id()
    try:
        profile = get_extraction_by_id(extraction_id=extraction_id, owner_id=owner_id)
        return jsonify({'success': True, 'profile': profile}), 200
    except SkillExtractionError as exc:
        return jsonify({'success': False, 'error': exc.message, 'error_code': exc.error_code}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to load extraction profile.'}), 500


@app.route('/api/skill-gap/candidates/<candidate_id>/skills', methods=['GET'])
def skill_gap_get_candidate_skills_endpoint(candidate_id):
    """Retrieve the latest owner-authorized structured candidate skill profile."""
    owner_id = _get_session_owner_id()
    try:
        profile = get_candidate_skill_profile(candidate_id=candidate_id, owner_id=owner_id)
        return jsonify({'success': True, 'profile': profile}), 200
    except SkillExtractionError as exc:
        return jsonify({'success': False, 'error': exc.message, 'error_code': exc.error_code}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to load candidate skill profile.'}), 500


@app.route('/api/skill-gap/analyze', methods=['POST'])
def skill_gap_analyze_endpoint():
    """Phase 3: Run deterministic candidate-to-role skill gap analysis with optional AI explanation."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'success': False, 'error': 'Invalid JSON payload.'}), 400

    candidate_id = data.get('candidate_id')
    role_id = data.get('role_id')
    seniority = data.get('seniority')
    include_ai = bool(data.get('include_ai_explanation', True))
    verified_profs = data.get('verified_proficiencies')

    if not isinstance(candidate_id, str) or not candidate_id.strip():
        return jsonify({'success': False, 'error': 'candidate_id is required.'}), 400
    if not isinstance(role_id, str) or not role_id.strip():
        return jsonify({'success': False, 'error': 'role_id is required.'}), 400
    if not isinstance(seniority, str) or not seniority.strip():
        return jsonify({'success': False, 'error': 'seniority is required.'}), 400
    if verified_profs is not None and not isinstance(verified_profs, list):
        return jsonify({'success': False, 'error': 'verified_proficiencies must be a list when provided.'}), 400

    owner_id = _get_session_owner_id()
    try:
        report = run_skill_gap_analysis(
            candidate_id=candidate_id.strip(),
            role_id=role_id.strip(),
            seniority=seniority.strip(),
            owner_id=owner_id,
            include_ai_explanation=include_ai,
            verified_proficiencies=verified_profs,
        )
        return jsonify({
            'success': True,
            'analysis_id': report['analysis_id'],
            'analysis_status': report['analysis_status'],
            'overall_verified_match_pct': report['overall_verified_match_pct'],
            'evidence_coverage_pct': report['evidence_coverage_pct'],
            'gap_summary': {
                'meets': len(report['meets_expectations']),
                'low': len(report['low_gaps']),
                'moderate': len(report['moderate_gaps']),
                'critical': len(report['critical_gaps']),
                'missing': len(report['missing_skills']),
                'unverified': len(report['unverified_skills']),
            },
            'report': report,
        }), 200
    except GapAnalysisError as exc:
        return jsonify({'success': False, 'error': exc.message, 'error_code': exc.error_code}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to run skill gap analysis right now.'}), 500


@app.route('/api/skill-gap/analysis/<analysis_id>', methods=['GET'])
def skill_gap_get_analysis_endpoint(analysis_id):
    """Retrieve a complete persisted Phase 3 gap analysis report (owner-authorized)."""
    owner_id = _get_session_owner_id()
    try:
        report = get_analysis_by_id(analysis_id=analysis_id, owner_id=owner_id)
        return jsonify({'success': True, 'report': report}), 200
    except GapAnalysisError as exc:
        return jsonify({'success': False, 'error': exc.message, 'error_code': exc.error_code}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to load skill gap analysis report.'}), 500


@app.route('/api/skill-gap/candidates/<candidate_id>/analyses', methods=['GET'])
def skill_gap_candidate_analyses_endpoint(candidate_id):
    """Return previous Phase 3 analysis records for an authorized candidate."""
    owner_id = _get_session_owner_id()
    try:
        items = list_candidate_analyses(candidate_id=candidate_id, owner_id=owner_id)
        return jsonify({'success': True, 'analyses': items}), 200
    except GapAnalysisError as exc:
        return jsonify({'success': False, 'error': exc.message, 'error_code': exc.error_code}), exc.status_code
    except Exception:
        return jsonify({'success': False, 'error': 'Unable to load candidate analyses.'}), 500


if __name__ == '__main__':
    app.run(debug=True)