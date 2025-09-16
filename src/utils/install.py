import sys
import subprocess
import ensurepip

# 1. Ensure pip is available in the venv
ensurepip.bootstrap()

# 2. Upgrade pip, setuptools, wheel
subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "pip", "setuptools", "wheel"])

# 3. Install CLIP and EasyOCR inside this venv
subprocess.check_call([sys.executable, "-m", "pip", "install", "git+https://github.com/openai/CLIP.git"])
subprocess.check_call([sys.executable, "-m", "pip", "install", "easyocr"])

# 4. Quick test
import clip, easyocr
print("CLIP Models:", clip.available_models())
print("EasyOCR Languages:", easyocr.Reader(['en']).lang_list)
