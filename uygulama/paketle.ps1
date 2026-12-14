# CV Uyarlayıcı'yı Windows masaüstü uygulaması olarak paketler (PyInstaller).
# Kullanım (proje kökünden):  powershell -ExecutionPolicy Bypass -File .\uygulama\paketle.ps1
# Çıktı: dist\CV Uyarlayici\CV Uyarlayici.exe  (klasörü olduğu gibi kopyalayıp dağıtabilirsin)
#
# Notlar:
# - Arayüz Windows'un WebView2 motoruyla açılır (Windows 10/11'de yüklü gelir).
# - API anahtarı pakete GİRMEZ: uygulama ilk açılışta Ayarlar ekranından ister ve
#   %APPDATA%\CVUyarlayici\ayarlar.json dosyasına yazar.
# - Anlam modeli (~220 MB) ilk kullanımda %APPDATA%\CVUyarlayici\onbellek altına bir kez iner.

$ErrorActionPreference = "Stop"
$kok = Split-Path $PSScriptRoot -Parent
Set-Location $kok
$py = Join-Path $kok ".venv\Scripts\python.exe"
& $py -m pip install -q pyinstaller pywebview

# Tüm paketleme ayarları uygulama\cv_uyarlayici.spec içinde (veri dosyaları, gizli modüller,
# ucrtbase.dll hariç tutma). Açık bir CV Uyarlayıcı dist klasörünü kilitleyebilir: önce kapat.
Get-Process "CV Uyarlayici" -ErrorAction SilentlyContinue | Stop-Process -Force
& $py -m PyInstaller --noconfirm --distpath "dist" --workpath "build" "uygulama\cv_uyarlayici.spec"

if ($LASTEXITCODE -ne 0) { throw "Paketleme başarısız" }
Write-Host "Hazır: $kok\dist\CV Uyarlayici\CV Uyarlayici.exe"
