#!/bin/bash
set -e

# CONFIG - ALTERE SUAS CREDENCIAIS AQUI
EMAIL="seu_email@icloud.com"
PASS="sua_senha_de_app"
DEST="/mnt/d/Arquivos/ICloud"

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$DIR/.venv"

# Setup
[ ! -d "$VENV" ] && python3 -m venv "$VENV"
source "$VENV/bin/activate"
pip install -q pyicloud requests 2>/dev/null

# Executar
export ICLOUD_EMAIL="$EMAIL"
export ICLOUD_PASS="$PASS"
export ICLOUD_DEST="$DEST"
python3 "$DIR/download_files.py"

echo -e "\nArquivos baixados:"
find "$DEST" -type f | head -20
echo "..."
echo "Total: $(find "$DEST" -type f | wc -l) arquivos"
