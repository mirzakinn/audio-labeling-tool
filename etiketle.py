#!/usr/bin/env python3
"""
🎧 Ses Etiketleme Aracı
Türkçe ses kayıtları için pozitif/negatif duygu etiketleme scripti.

Kullanım:
    source venv/bin/activate
    python etiketle.py

Kontroller:
    R  → Mevcut ses dosyasını tekrar oynat
    1  → Dosyayı pozitif/ klasörüne taşı
    2  → Dosyayı negatif/ klasörüne taşı
    N  → Dosyayı atla (etiketlemeden sonrakine geç)
    S  → İlerlemeyi kaydet ve güvenli çık

Proje: TÜBİTAK 2209-B | Mirzahan AKIN
"""

import atexit
import json
import os
import signal
import shutil
import sys
import tempfile

import readchar
import sounddevice as sd
import soundfile as sf

# ─── Ayarlar ──────────────────────────────────────────────────────────────────

BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recordings", "TR_ORIGINAL")
PROGRESS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "progress.json")
TOTAL_FOLDERS = 72

# Global ilerleme durumu — signal handler'dan erişim için
_current_progress = None

# ─── Yardımcı Fonksiyonlar ───────────────────────────────────────────────────


def _emergency_save(signum=None, frame=None):
    """Beklenmedik kapanmada ilerlemeyi kaydet."""
    global _current_progress
    if _current_progress:
        try:
            save_progress(_current_progress)
            print(f"\n💾 Acil kayıt yapıldı (sinyal: {signum}).")
        except Exception:
            pass
    sd.stop()
    sys.exit(0)


def load_progress():
    """Kayıtlı ilerlemeyi yükle. Yoksa baştan başla."""
    default = {"folder": 1, "file_index": 0, "stats": {"pozitif": 0, "negatif": 0, "toplam": 0, "atlanan": 0}}
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            # Eski formatla uyumluluk: atlanan sayacı yoksa ekle
            if "atlanan" not in data.get("stats", {}):
                data["stats"]["atlanan"] = 0
            print(f"💾 Kayıtlı ilerleme bulundu: Klasör {data.get('folder', 1)}, Dosya {data.get('file_index', 0)}")
            return data
        except (json.JSONDecodeError, KeyError, TypeError):
            print("⚠️  Bozuk progress.json, baştan başlanıyor.")
    return default


def save_progress(progress):
    """
    İlerlemeyi progress.json dosyasına atomik olarak kaydet.
    Önce geçici dosyaya yaz, sonra rename yap — yazma sırasında çökerse veri kaybı olmaz.
    """
    global _current_progress
    _current_progress = progress
    dir_name = os.path.dirname(PROGRESS_FILE)
    try:
        fd, tmp_path = tempfile.mkstemp(dir=dir_name, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(progress, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, PROGRESS_FILE)
    except Exception:
        # Atomik yazma başarısızsa doğrudan yaz
        with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
            json.dump(progress, f, ensure_ascii=False, indent=2)


def scan_folders():
    """Tüm klasörleri tara ve sıralı liste döndür."""
    if not os.path.isdir(BASE_DIR):
        print(f"❌ Klasör bulunamadı: {BASE_DIR}")
        return []
    folders = []
    try:
        for name in os.listdir(BASE_DIR):
            full_path = os.path.join(BASE_DIR, name)
            if os.path.isdir(full_path):
                try:
                    num = int(name)
                    folders.append((num, full_path))
                except ValueError:
                    continue
    except PermissionError as e:
        print(f"❌ Erişim hatası: {e}")
        return []
    folders.sort(key=lambda x: x[0])
    return folders


def get_unlabeled_files(folder_path):
    """
    Bir klasördeki etiketlenmemiş .wav dosyalarını listele.
    Zaten pozitif/ veya negatif/ içinde olanları atla.
    """
    files = []
    for fname in sorted(os.listdir(folder_path)):
        if fname.lower().endswith(".wav"):
            full_path = os.path.join(folder_path, fname)
            if os.path.isfile(full_path):
                files.append(full_path)
    return files


def ensure_label_dirs(folder_path):
    """pozitif/ ve negatif/ alt klasörlerini oluştur (varsa dokunma)."""
    for label in ("pozitif", "negatif"):
        label_dir = os.path.join(folder_path, label)
        os.makedirs(label_dir, exist_ok=True)


def play_audio(file_path):
    """
    Ses dosyasını non-blocking olarak oynat.
    Önceki çalma devam ediyorsa önce durdur.
    """
    sd.stop()
    try:
        data, samplerate = sf.read(file_path)
        sd.play(data, samplerate)
    except Exception as e:
        print(f"\n  ⚠️  Ses oynatılamadı: {e}")
        print("  Yine de etiketleme yapabilirsiniz.")


def move_file(file_path, folder_path, label):
    """
    Dosyayı pozitif/ veya negatif/ klasörüne taşı.
    Döndürür: True (başarılı), False (hata).
    """
    dest_dir = os.path.join(folder_path, label)
    dest_path = os.path.join(dest_dir, os.path.basename(file_path))
    try:
        shutil.move(file_path, dest_path)
        return True
    except Exception as e:
        print(f"\n  ❌ Taşıma hatası: {e}")
        return False


def clear_line():
    """İmleç satırını temizle."""
    sys.stdout.write("\r\033[K")
    sys.stdout.flush()


def display_ui(folder_num, total_folders, file_index, total_files, filename):
    """Terminal arayüzünü göster."""
    print("\n" + "─" * 50)
    print(f"  Klasör : {folder_num}/{total_folders}")
    print(f"  Dosya  : {file_index + 1}/{total_files} → {filename}")
    print("─" * 50)
    print("  [R] Tekrar Dinle  [1] Pozitif  [2] Negatif  [N] Atla  [S] Çık")
    print("─" * 50)


# ─── Ana Program ─────────────────────────────────────────────────────────────


def main():
    # Signal handler'ları kur — beklenmedik kapanmada ilerleme kaydedilsin
    signal.signal(signal.SIGTERM, _emergency_save)
    signal.signal(signal.SIGHUP, _emergency_save)
    atexit.register(lambda: sd.stop())

    print("\n🎧 Ses Etiketleme Aracı Başlatılıyor...")
    print("=" * 50)

    # Klasörleri tara
    folders = scan_folders()
    if not folders:
        print("❌ Hiç klasör bulunamadı!")
        return

    total_folder_count = len(folders)
    print(f"📁 {total_folder_count} klasör bulundu.")

    # İlerlemeyi yükle
    progress = load_progress()
    start_folder = progress.get("folder", 1)
    start_file_index = progress.get("file_index", 0)
    stats = progress.get("stats", {"pozitif": 0, "negatif": 0, "toplam": 0})

    print(f"📊 Şu ana kadar: {stats['pozitif']} pozitif, {stats['negatif']} negatif, {stats.get('atlanan', 0)} atlanan, {stats['toplam']} toplam")
    print("=" * 50)

    # Klasör döngüsü
    for folder_num, folder_path in folders:
        # Kaldığı klasörden devam et
        if folder_num < start_folder:
            continue

        # Alt klasörleri oluştur
        ensure_label_dirs(folder_path)

        # Etiketlenmemiş dosyaları al
        files = get_unlabeled_files(folder_path)
        if not files:
            print(f"\n  📂 Klasör {folder_num}: Etiketlenecek dosya yok, geçiliyor...")
            # Bir sonraki klasöre geçerken file_index'i sıfırla
            start_file_index = 0
            continue

        total_files = len(files)

        # Dosya döngüsü
        for i in range(len(files)):
            # Kaldığı dosyadan devam et
            if folder_num == start_folder and i < start_file_index:
                continue

            file_path = files[i]
            filename = os.path.basename(file_path)

            # Dosyanın hala mevcut olduğunu kontrol et (taşınmış olabilir)
            if not os.path.exists(file_path):
                continue

            # UI göster ve sesi çal
            display_ui(folder_num, total_folder_count, i, total_files, filename)
            play_audio(file_path)

            # Tuş okuma döngüsü
            while True:
                try:
                    key = readchar.readchar().lower()
                except KeyboardInterrupt:
                    # Ctrl+C ile çıkış — ilerlemeyi kaydet
                    print("\n\n⚠️  Ctrl+C algılandı. İlerleme kaydediliyor...")
                    progress = {
                        "folder": folder_num,
                        "file_index": i,
                        "stats": stats
                    }
                    save_progress(progress)
                    sd.stop()
                    print("💾 İlerleme kaydedildi. Program kapatılıyor.")
                    return

                if key == "r":
                    clear_line()
                    print("  🔄 Tekrar oynatılıyor...")
                    play_audio(file_path)

                elif key == "1":
                    sd.stop()
                    if move_file(file_path, folder_path, "pozitif"):
                        stats["pozitif"] += 1
                        stats["toplam"] += 1
                        print(f"  ✅ pozitif/ klasörüne taşındı → sonraki dosyaya geçiliyor")
                        # Her taşıma sonrası otomatik kaydet
                        progress = {
                            "folder": folder_num,
                            "file_index": i + 1,
                            "stats": stats
                        }
                        save_progress(progress)
                    break

                elif key == "2":
                    sd.stop()
                    if move_file(file_path, folder_path, "negatif"):
                        stats["negatif"] += 1
                        stats["toplam"] += 1
                        print(f"  ✅ negatif/ klasörüne taşındı → sonraki dosyaya geçiliyor")
                        # Her taşıma sonrası otomatik kaydet
                        progress = {
                            "folder": folder_num,
                            "file_index": i + 1,
                            "stats": stats
                        }
                        save_progress(progress)
                    break

                elif key == "n":
                    sd.stop()
                    stats["toplam"] += 1
                    stats["atlanan"] = stats.get("atlanan", 0) + 1
                    print(f"  ⏭️  Atlandı → sonraki dosyaya geçiliyor")
                    progress = {
                        "folder": folder_num,
                        "file_index": i + 1,
                        "stats": stats
                    }
                    save_progress(progress)
                    break

                elif key == "s":
                    sd.stop()
                    progress = {
                        "folder": folder_num,
                        "file_index": i,
                        "stats": stats
                    }
                    save_progress(progress)
                    print(f"\n💾 İlerleme kaydedildi.")
                    print(f"📊 Oturum özeti: {stats['pozitif']} pozitif, {stats['negatif']} negatif, {stats.get('atlanan', 0)} atlanan, {stats['toplam']} toplam")
                    print("👋 Program kapatılıyor.\n")
                    return

        # Klasör tamamlandıysa file_index'i sıfırla
        start_file_index = 0
        print(f"\n  🎉 Klasör {folder_num} tamamlandı!")

    # Tüm klasörler tamamlandı
    sd.stop()
    print("\n" + "=" * 50)
    print("🎉 Tüm dosyalar etiketlendi!")
    print(f"📊 Toplam: {stats['pozitif']} pozitif, {stats['negatif']} negatif, {stats.get('atlanan', 0)} atlanan, {stats['toplam']} toplam")
    print("=" * 50 + "\n")


if __name__ == "__main__":
    main()
