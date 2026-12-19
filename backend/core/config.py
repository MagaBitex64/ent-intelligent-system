import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT_DIR / '.env'
if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH)

DATABASE_URL = os.environ.get('DATABASE_URL', '')
JWT_SECRET = os.environ.get('JWT_SECRET', 'phenomenon-lms-dev-secret-change-in-production')
JWT_ALGORITHM = 'HS256'
JWT_EXPIRES_MINUTES = 60 * 24 * 7  # 7 days
APP_ENV = os.environ.get('APP_ENV', 'development')
PRODUCTION_ADMIN_EMAIL = os.environ.get('PRODUCTION_ADMIN_EMAIL', 'nurdildanurasyl7@gmail.com').strip().lower()
CORS_ORIGINS = [value.strip() for value in os.environ.get('CORS_ORIGINS', 'http://localhost:3001').split(',') if value.strip()]
MAX_USER_STORAGE_BYTES = int(os.environ.get('MAX_USER_STORAGE_BYTES', str(500 * 1024 * 1024)))
MAX_USER_FILES = int(os.environ.get('MAX_USER_FILES', '200'))

# UNT diploma cohort collection is intentionally disabled until the operator
# configures the consent notice and the keyed pseudonymization secret.
ENT_RESEARCH_OPERATOR_NAME = os.environ.get('ENT_RESEARCH_OPERATOR_NAME', '').strip()
ENT_RESEARCH_OPERATOR_BIN = os.environ.get('ENT_RESEARCH_OPERATOR_BIN', '').strip()
ENT_RESEARCH_CONSENT_VALID_UNTIL = os.environ.get('ENT_RESEARCH_CONSENT_VALID_UNTIL', '').strip()
ENT_RESEARCH_DATA_LOCATION = os.environ.get('ENT_RESEARCH_DATA_LOCATION', '').strip()
ENT_RESEARCH_THIRD_PARTIES = os.environ.get('ENT_RESEARCH_THIRD_PARTIES', '').strip()
ENT_RESEARCH_CROSS_BORDER = os.environ.get('ENT_RESEARCH_CROSS_BORDER', '').strip()
ENT_RESEARCH_PSEUDONYM_SECRET = os.environ.get('ENT_RESEARCH_PSEUDONYM_SECRET', '')
ENT_RESEARCH_CONSENT_VERSION = os.environ.get('ENT_RESEARCH_CONSENT_VERSION', 'ent-research-consent-v1').strip()


def ent_research_consent_settings():
    from datetime import date
    try:
        consent_valid_until = date.fromisoformat(ENT_RESEARCH_CONSENT_VALID_UNTIL)
    except ValueError:
        consent_valid_until = None
    consent_ready = all((ENT_RESEARCH_OPERATOR_NAME, ENT_RESEARCH_OPERATOR_BIN,
                         consent_valid_until and consent_valid_until >= date.today(),
                         ENT_RESEARCH_DATA_LOCATION, ENT_RESEARCH_THIRD_PARTIES,
                         ENT_RESEARCH_CROSS_BORDER.lower() in ('yes', 'no')))
    pseudonymization_ready = len(ENT_RESEARCH_PSEUDONYM_SECRET) >= 32
    return {
        'operator_name': ENT_RESEARCH_OPERATOR_NAME,
        'operator_bin': ENT_RESEARCH_OPERATOR_BIN,
        'consent_valid_until': consent_valid_until.isoformat() if consent_valid_until else '',
        'data_location': ENT_RESEARCH_DATA_LOCATION,
        'third_parties': ENT_RESEARCH_THIRD_PARTIES,
        'cross_border': ENT_RESEARCH_CROSS_BORDER.lower(),
        'consent_version': ENT_RESEARCH_CONSENT_VERSION,
        'consent_ready': consent_ready,
        'pseudonymization_ready': pseudonymization_ready,
        'ready': consent_ready and pseudonymization_ready,
    }


def validate_production_config():
    if APP_ENV != 'production':
        return
    from urllib.parse import urlparse
    if len(JWT_SECRET) < 32 or any(word in JWT_SECRET.lower() for word in ('change', 'generate', 'dev-secret')):
        raise RuntimeError('A random production JWT_SECRET of at least 32 characters is required')
    if not DATABASE_URL:
        raise RuntimeError('DATABASE_URL is required')
    db_password = urlparse(DATABASE_URL).password or ''
    if len(db_password) < 16 or any(word in db_password.lower() for word in ('change', 'password')):
        raise RuntimeError('A strong production database password is required')
    if not CORS_ORIGINS or any(origin == '*' or not origin.startswith('https://') for origin in CORS_ORIGINS):
        raise RuntimeError('Explicit HTTPS CORS_ORIGINS are required')
    if not FRONTEND_BASE_URL.startswith('https://') or urlparse(FRONTEND_BASE_URL).hostname in ('localhost', '127.0.0.1'):
        raise RuntimeError('An external HTTPS FRONTEND_BASE_URL is required')

BREVO_API_KEY = os.environ.get('BREVO_API_KEY', '')
BREVO_SENDER_ID = os.environ.get('BREVO_SENDER_ID', '')
FRONTEND_BASE_URL = os.environ.get('FRONTEND_BASE_URL', 'http://localhost:3001').rstrip('/')
PASSWORD_RESET_EXPIRES_MINUTES = int(os.environ.get('PASSWORD_RESET_EXPIRES_MINUTES', '30'))
PASSWORD_RESET_MAX_PER_HOUR = int(os.environ.get('PASSWORD_RESET_MAX_PER_HOUR', '3'))

UPLOAD_DIR = os.environ.get('UPLOAD_DIR', os.path.join(ROOT_DIR, 'uploads'))

MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB

ALLOWED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".txt": "text/plain",
    ".zip": "application/zip",
}
