#!/usr/bin/env python3
"""
iCloud Photos Downloader com paralelismo
"""

import os
import sys
import time
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
import queue

try:
    from pyicloud import PyiCloudService
    from pyicloud.exceptions import PyiCloudFailedLoginException
except ImportError:
    print("Erro: pyicloud não instalado. Execute: pip install pyicloud")
    sys.exit(1)

# Configurações de paralelismo
NUM_WORKERS = 10  # Número de downloads simultâneos

class ICloudDownloader:
    def __init__(self, email, dest_dir):
        self.email = email
        self.dest_dir = Path(dest_dir)
        self.api = None
        self.cookie_dir = Path.home() / ".pyicloud"

        # Contadores thread-safe
        self.lock = Lock()
        self.downloaded = 0
        self.skipped = 0
        self.errors = 0
        self.stats_by_year = {}
        self.total = 0

    def authenticate(self, password):
        """Autenticar no iCloud"""
        print(f"\n{'='*50}")
        print("AUTENTICAÇÃO DO ICLOUD")
        print(f"{'='*50}")
        print(f"\nEmail: {self.email}")

        try:
            self.api = PyiCloudService(self.email, password)
        except PyiCloudFailedLoginException as e:
            print(f"\n[ERRO] Falha no login: {e}")
            return False

        if self.api.requires_2fa:
            print("\n" + "="*50)
            print("AUTENTICAÇÃO DE DOIS FATORES NECESSÁRIA")
            print("="*50)
            print("\nUm código foi enviado para seus dispositivos Apple.")
            print("Verifique seu iPhone, iPad ou Mac.")

            code = input("\nDigite o código de 6 dígitos: ").strip()

            result = self.api.validate_2fa_code(code)
            if not result:
                print("[ERRO] Código inválido!")
                return False

            if not self.api.is_trusted_session:
                print("\nConfiando nesta sessão...")
                self.api.trust_session()

            print("[OK] Autenticação 2FA bem-sucedida!")

        elif self.api.requires_2sa:
            print("\n" + "="*50)
            print("VERIFICAÇÃO EM DUAS ETAPAS")
            print("="*50)

            devices = self.api.trusted_devices
            for i, device in enumerate(devices):
                device_name = device.get('deviceName', f'Dispositivo {i+1}')
                print(f"  {i+1}) {device_name}")

            device_idx = int(input("\nEscolha o dispositivo para receber o código: ")) - 1
            device = devices[device_idx]

            if not self.api.send_verification_code(device):
                print("[ERRO] Falha ao enviar código!")
                return False

            code = input("Digite o código recebido: ").strip()
            if not self.api.validate_verification_code(device, code):
                print("[ERRO] Código inválido!")
                return False

        print("\n[OK] Autenticação bem-sucedida!")
        return True

    def get_photo_year(self, photo):
        """Extrair ano da foto"""
        try:
            if hasattr(photo, 'created') and photo.created:
                return photo.created.year
            if hasattr(photo, 'asset_date') and photo.asset_date:
                return photo.asset_date.year
            if hasattr(photo, 'added_date') and photo.added_date:
                return photo.added_date.year
        except:
            pass
        return None

    def download_single_photo(self, photo_data):
        """Baixar uma única foto (executado em thread)"""
        idx, photo = photo_data

        try:
            # Obter ano
            year = self.get_photo_year(photo)
            if year is None:
                year = "Sem_Data"
            else:
                year = str(year)

            # Criar pasta do ano
            year_dir = self.dest_dir / year
            year_dir.mkdir(exist_ok=True)

            # Nome do arquivo
            filename = photo.filename
            dest_path = year_dir / filename

            # Verificar se já existe
            if dest_path.exists():
                with self.lock:
                    self.skipped += 1
                return f"[{idx}/{self.total}] Pulando (já existe): {filename}"

            # Download - usando chunks para garantir arquivo completo
            response = photo.download()

            # Salvar em arquivo temporário primeiro, depois mover
            temp_path = dest_path.with_suffix('.tmp')

            with open(temp_path, 'wb') as f:
                # Ler em chunks de 1MB
                for chunk in response.iter_content(chunk_size=1024*1024):
                    if chunk:
                        f.write(chunk)

            # Mover arquivo temporário para destino final
            temp_path.rename(dest_path)

            with self.lock:
                self.downloaded += 1
                self.stats_by_year[year] = self.stats_by_year.get(year, 0) + 1

            return f"[{idx}/{self.total}] ✓ {filename} -> {year}/"

        except Exception as e:
            # Limpar arquivo temporário se existir
            try:
                temp_path = dest_path.with_suffix('.tmp')
                if temp_path.exists():
                    temp_path.unlink()
            except:
                pass

            with self.lock:
                self.errors += 1
            return f"[{idx}/{self.total}] ✗ ERRO {photo.filename}: {e}"

    def print_progress(self, start_time, message=None):
        """Imprime barra de progresso"""
        with self.lock:
            processed = self.downloaded + self.skipped + self.errors
            downloaded = self.downloaded
            skipped = self.skipped
            errors = self.errors

        percent = (processed / self.total) * 100 if self.total > 0 else 0
        elapsed = time.time() - start_time

        # Calcular velocidade e tempo restante
        speed = processed / max(elapsed, 0.1)
        remaining = (self.total - processed) / max(speed, 0.1)

        # Barra de progresso
        bar_width = 30
        filled = int(bar_width * processed / self.total) if self.total > 0 else 0
        bar = '█' * filled + '░' * (bar_width - filled)

        # Formatar tempo restante
        if remaining < 60:
            eta = f"{remaining:.0f}s"
        elif remaining < 3600:
            eta = f"{remaining/60:.0f}m"
        else:
            eta = f"{remaining/3600:.1f}h"

        # Linha de status
        status = f"\r[{bar}] {percent:5.1f}% | {processed}/{self.total} | ✓{downloaded} ⏭{skipped} ✗{errors} | {speed:.1f}/s | ETA: {eta}  "
        sys.stdout.write(status)
        sys.stdout.flush()

    def download_photos(self):
        """Baixar todas as fotos com paralelismo"""
        if not self.api:
            print("[ERRO] Não autenticado!")
            return False

        print(f"\n{'='*60}")
        print("              BAIXANDO FOTOS DO ICLOUD")
        print(f"{'='*60}")

        # Acessar fotos
        try:
            print("\n⏳ Carregando lista de fotos do iCloud...")
            print("   (isso pode demorar alguns minutos para bibliotecas grandes)")
            photos = self.api.photos.all
            # Converter para lista para ter acesso ao tamanho real
            print("⏳ Contando fotos...")
            photo_list_raw = list(photos)
            self.total = len(photo_list_raw)
            print(f"✓ Total de fotos/vídeos encontrados: {self.total}")
        except Exception as e:
            print(f"[ERRO] Não foi possível acessar as fotos: {e}")
            return False

        if self.total == 0:
            print("Nenhuma foto encontrada.")
            return True

        # Criar diretório destino
        self.dest_dir.mkdir(parents=True, exist_ok=True)

        print(f"\n📁 Destino: {self.dest_dir}")
        print(f"⚡ Workers paralelos: {NUM_WORKERS}")
        print(f"\n{'─'*60}")
        print("Legenda: ✓ Baixado | ⏭ Já existia | ✗ Erro")
        print(f"{'─'*60}\n")

        # Preparar lista de fotos com índice
        photo_list = list(enumerate(photo_list_raw, 1))

        # Download paralelo
        start_time = time.time()
        completed_count = 0

        with ThreadPoolExecutor(max_workers=NUM_WORKERS) as executor:
            futures = [executor.submit(self.download_single_photo, p) for p in photo_list]

            for future in as_completed(futures):
                try:
                    result = future.result()
                    completed_count += 1

                    # Atualizar progresso a cada arquivo
                    self.print_progress(start_time)

                except Exception as e:
                    print(f"\n[ERRO] Exception: {e}")

        # Progresso final
        print()  # Nova linha após barra de progresso

        elapsed = time.time() - start_time

        # Resumo final
        print(f"\n{'='*60}")
        print("                   RESUMO DO DOWNLOAD")
        print(f"{'='*60}")
        print(f"  📊 Total processado:  {self.total:,}")
        print(f"  ✓  Baixados:          {self.downloaded:,}")
        print(f"  ⏭  Já existiam:       {self.skipped:,}")
        print(f"  ✗  Erros:             {self.errors:,}")
        print(f"{'─'*60}")
        print(f"  ⏱  Tempo total:       {elapsed:.1f} segundos")
        print(f"  ⚡ Velocidade média:  {self.downloaded / max(elapsed, 1):.1f} fotos/segundo")
        print(f"{'─'*60}")
        print(f"\n📅 Arquivos por ano:")
        for year in sorted(self.stats_by_year.keys()):
            print(f"     {year}: {self.stats_by_year[year]:,} arquivos")
        print(f"\n📁 Local: {self.dest_dir}")
        print(f"{'='*60}")

        return True


def main():
    if len(sys.argv) < 3:
        print("Uso: python icloud_download.py <email> <destino>")
        sys.exit(1)

    email = sys.argv[1]
    dest_dir = sys.argv[2]
    password = os.environ.get('ICLOUD_PASS', '')

    downloader = ICloudDownloader(email, dest_dir)

    if not downloader.authenticate(password):
        sys.exit(1)

    if not downloader.download_photos():
        sys.exit(1)

    print("\n[OK] Processo concluído com sucesso!")


if __name__ == "__main__":
    main()
