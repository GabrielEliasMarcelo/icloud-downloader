import os
import sys
import time
from pathlib import Path
from pyicloud import PyiCloudService

EMAIL = os.environ.get("ICLOUD_EMAIL", "")
PASS = os.environ.get("ICLOUD_PASS", "")
DEST = Path(os.environ.get("ICLOUD_DEST", "/mnt/e/ICloudLarissa/Arquivos"))

# Extensões de imagem/video para IGNORAR
IGNORE_EXT = {'.jpg', '.jpeg', '.png', '.gif', '.heic', '.heif', '.bmp', '.tiff', '.tif',
              '.mov', '.mp4', '.avi', '.mkv', '.m4v', '.3gp', '.webm', '.webp'}

print("="*50)
print("iCloud Drive Downloader (Arquivos/PDFs)")
print("="*50)
print(f"\nEmail: {EMAIL}")
print(f"Destino: {DEST}")
print(f"Ignorando: fotos e videos\n")

DEST.mkdir(parents=True, exist_ok=True)

ok = 0
skip = 0
err = 0
ignored = 0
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

def download_file(item, dest_path):
    """Baixa um arquivo do iCloud Drive"""
    for attempt in range(3):
        try:
            response = item.open(stream=True)
            with open(dest_path, 'wb') as f:
                if hasattr(response, 'iter_content'):
                    for chunk in response.iter_content(chunk_size=1024*1024):
                        if chunk:
                            f.write(chunk)
                elif hasattr(response, 'content'):
                    f.write(response.content)
                elif hasattr(response, 'read'):
                    f.write(response.read())
                elif isinstance(response, bytes):
                    f.write(response)
                else:
                    f.write(response.raw.read())
            return True
        except Exception as e:
            if attempt < 2:
                time.sleep(2)
            else:
                raise e
    return False

def process_folder(folder, dest_folder, depth=0):
    """Processa uma pasta recursivamente"""
    global ok, skip, err, ignored, total

    indent = "  " * depth

    try:
        for item_name in folder.dir():
            item = folder[item_name]
            total += 1

            try:
                # Se for pasta, processar recursivamente
                if item.type == 'folder':
                    new_dest = dest_folder / item_name
                    new_dest.mkdir(parents=True, exist_ok=True)
                    print(f"{indent}[PASTA] {item_name}/")
                    process_folder(item, new_dest, depth + 1)

                # Se for arquivo
                elif item.type == 'file':
                    ext = Path(item_name).suffix.lower()

                    # Ignorar fotos e videos
                    if ext in IGNORE_EXT:
                        ignored += 1
                        continue

                    dest_path = dest_folder / item_name

                    # Verificar se já existe
                    if dest_path.exists():
                        skip += 1
                        print(f"{indent}[SKIP] {item_name}")
                        continue

                    # Baixar
                    print(f"{indent}[{total}] Baixando: {item_name}", end=" ", flush=True)
                    download_file(item, dest_path)
                    print("OK")
                    ok += 1

            except Exception as e:
                err += 1
                print(f"{indent}[ERRO] {item_name}: {e}")
                time.sleep(1)

    except Exception as e:
        print(f"{indent}[ERRO] Ao listar pasta: {e}")

api = login()

print("Acessando iCloud Drive...")

while True:
    try:
        drive = api.drive

        print("\nListando arquivos do iCloud Drive...\n")

        # Processar raiz do iCloud Drive
        process_folder(drive, DEST)

        break
    except Exception as e:
        print(f"\n\nConexao perdida: {e}")
        print(f"Progresso: OK={ok} SKIP={skip} ERR={err} IGNORADOS={ignored}")
        print("Reconectando em 10 segundos...\n")
        time.sleep(10)
        api = login()
        print("Continuando downloads...\n")

print(f"\n{'='*50}")
print(f"CONCLUIDO!")
print(f"  Baixados:  {ok}")
print(f"  Pulados:   {skip}")
print(f"  Ignorados: {ignored} (fotos/videos)")
print(f"  Erros:     {err}")
print(f"  Total:     {total}")
print(f"\nLocal: {DEST}")
print("="*50)
