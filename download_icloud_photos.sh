#!/bin/bash
set -e

# CONFIG - ALTERE SUAS CREDENCIAIS AQUI
EMAIL="seu_email@icloud.com"
PASS="sua_senha_de_app"
DEST="/mnt/d/Fotos/ICloud"

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$DIR/.venv"

# Setup
[ ! -d "$VENV" ] && python3 -m venv "$VENV"
source "$VENV/bin/activate"
pip install -q pyicloud requests 2>/dev/null

# Criar script Python externo
cat > "$DIR/download.py" << 'PYEOF'
import os
import sys
import time
from pathlib import Path
from pyicloud import PyiCloudService

EMAIL = os.environ.get("ICLOUD_EMAIL", "")
PASS = os.environ.get("ICLOUD_PASS", "")
DEST = Path(os.environ.get("ICLOUD_DEST", "/mnt/e/ICloudLarissa"))

print("="*50)
print("iCloud Photos Downloader")
print("="*50)
print(f"\nEmail: {EMAIL}")
print(f"Destino: {DEST}\n")

DEST.mkdir(parents=True, exist_ok=True)

ok = 0
skip = 0
err = 0
total = 0

def login():
    for attempt in range(10):
        try:
            print(f"Autenticando... (tentativa {attempt+1})")
            api = PyiCloudService(EMAIL, PASS)
            if api.requires_2fa:
                print("\n[2FA] Digite o codigo do seu iPhone:")
                code = input("> ").strip()
                api.validate_2fa_code(code)
                if not api.is_trusted_session:
                    api.trust_session()
                print("OK!\n")
            return api
        except Exception as e:
            if "503" in str(e) or "Temporarily Unavailable" in str(e):
                wait = 60 * (attempt + 1)
                print(f"Apple bloqueou temporariamente. Aguardando {wait}s...")
                time.sleep(wait)
            else:
                raise e
    raise Exception("Falha ao conectar apos 10 tentativas")

def download_photo(photo, path):
    for attempt in range(3):
        try:
            response = photo.download()
            with open(path, 'wb') as f:
                if isinstance(response, bytes):
                    f.write(response)
                elif hasattr(response, 'iter_content'):
                    for chunk in response.iter_content(chunk_size=1024*1024):
                        if chunk:
                            f.write(chunk)
                elif hasattr(response, 'content'):
                    f.write(response.content)
                elif hasattr(response, 'read'):
                    f.write(response.read())
                else:
                    f.write(bytes(response))
            if path.stat().st_size < 1000:
                path.unlink()
                raise Exception("Arquivo muito pequeno")
            return True
        except Exception as e:
            if attempt < 2:
                time.sleep(2)
            else:
                raise e
    return False

api = login()

while True:
    try:
        print("Carregando fotos...")
        for photo in api.photos.all:
            total += 1
            try:
                year = "Sem_Data"
                if hasattr(photo, 'created') and photo.created:
                    year = str(photo.created.year)
                elif hasattr(photo, 'asset_date') and photo.asset_date:
                    year = str(photo.asset_date.year)

                folder = DEST / year
                folder.mkdir(exist_ok=True)
                filename = photo.filename
                path = folder / filename

                if path.exists():
                    skip += 1
                    print(f"[{total}] SKIP: {filename}")
                    continue

                print(f"[{total}] Baixando: {filename} -> {year}/", end=" ", flush=True)
                download_photo(photo, path)
                print("OK")
                ok += 1
            except Exception as e:
                err += 1
                print(f"ERRO: {e}")
                time.sleep(1)
        break
    except Exception as e:
        print(f"\n\nConexao perdida: {e}")
        print(f"Progresso: OK={ok} SKIP={skip} ERR={err}")
        print("Reconectando em 10 segundos...\n")
        time.sleep(10)
        api = login()
        print("Continuando downloads...\n")

print(f"\n{'='*50}")
print(f"CONCLUIDO!")
print(f"  Baixados: {ok}")
print(f"  Pulados: {skip}")
print(f"  Erros: {err}")
print(f"  Total: {total}")
print("="*50)
PYEOF

# Executar
export ICLOUD_EMAIL="$EMAIL"
export ICLOUD_PASS="$PASS"
export ICLOUD_DEST="$DEST"
python3 "$DIR/download.py"

echo -e "\nArquivos por ano:"
for d in "$DEST"/*; do [ -d "$d" ] && echo "  $(basename $d): $(find "$d" -type f | wc -l)"; done
