#!/bin/bash
set -euo pipefail
install -d -m 700 /opt/sahayak/data
if [ ! -f /opt/sahayak/runtime.env ]; then
  umask 077
  python3 - <<'PY'
import secrets
from cryptography.fernet import Fernet
from pathlib import Path
Path('/opt/sahayak/runtime.env').write_text(
    'SECRET_KEY='+secrets.token_urlsafe(48)+'\n'
    'IDENTITY_ENCRYPTION_KEY='+Fernet.generate_key().decode()+'\n'
    'IDENTITY_ENCRYPTION_REQUIRED=1\n'
    'FRONTEND_ORIGIN=https://sahayak-three-sigma.vercel.app\n'
    'CORS_ORIGINS=https://sahayak-three-sigma.vercel.app\n'
    'DEMO_MODE=0\n')
PY
fi
cd /opt/sahayak/app/deploy/aws
docker compose -p sahayak up -d --build
