#!/usr/bin/env bash

cd ../

echo "Check Python installation..."
if ! command -v python3 >/dev/null 2>&1; then
    echo "Python is not installed"
    exit 1
fi

echo "Python version check..."
PYTHON_MAJOR=$(python3 -c 'import sys; print(sys.version_info[0])')
PYTHON_MINOR=$(python3 -c 'import sys; print(sys.version_info[1])')
if [ "$PYTHON_MAJOR" -lt 3 ] || { [ "$PYTHON_MAJOR" -eq 3 ] && [ "$PYTHON_MINOR" -lt 10 ]; }; then
    echo "The old version of Python is installed. Install the version no lower than 3.10"
    exit 1
fi


echo "Checking the virtual environment..."
if [ ! -d "venv" ]; then
    echo "Creating a virtual environment..."
    python3 -m venv venv
fi

echo "Activating the virtual environment..."
source venv/bin/activate


echo "Installing dependencies..."
pip install -r requirements.txt

if [ $? -ne 0 ]; then
    echo "[ERROR] Dependency install error"
    read -r -p "Press Enter to exit..."
    exit 1
fi

clear
python -m nuitka \
    --onefile \
    --assume-yes-for-downloads \
    --enable-plugin=tk-inter \
    --include-package=core \
    --include-package=data \
    --include-package=pages \
    --include-package=ui \
    --include-data-files=resources/logo.png=resources/logo.png \
    --python-flag=no_docstrings \
    --output-dir=build \
    --output-filename=rtsp-emulator \
    --jobs=4 \
    --lto=yes \
    --show-progress \
    --show-memory \
    main.py

if [ $? -ne 0 ]; then
    echo "[ERROR] Compilation error"
    read -r -p "Press Enter to exit..."
    exit 1
fi

cd ./build/

mkdir -p ./release/x86_64
cp ./rtsp-emulator ./release/x86_64/
cp ../resources/logo.png ./release/x86_64/rtsp-emulator.png
chmod +x release/x86_64/rtsp-emulator

cat > ./release/x86_64/rtsp-emulator.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=RTSP IP Camera Emulator
Exec=rtsp-emulator
Icon=rtsp-emulator.png
Terminal=false
Categories=Utility;AudioVideo;
EOF

tar -C release -czf rtsp-emulator-linux-x86_64.tar.gz x86_64/rtsp-emulator x86_64/rtsp-emulator.png x86_64/rtsp-emulator.desktop
