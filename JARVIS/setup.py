"""
J.A.R.V.I.S. setup.py
Run: pip install -e .
"""
from setuptools import setup, find_packages

setup(
    name="jarvis-ai",
    version="2.0.0",
    description="J.A.R.V.I.S. – Just A Rather Very Intelligent System",
    author="Stark Industries",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    python_requires=">=3.10",
    install_requires=[
        "groq>=0.9.0",
        "faster-whisper>=1.0.3",
        "sounddevice>=0.4.7",
        "numpy<2.0.0",
        "webrtcvad>=2.0.10",
        "rapidfuzz>=3.6.1",
        "pyttsx3>=2.90",
        "pygame>=2.1.0",
        "pyautogui>=0.9.54",
        "psutil>=5.9.0",
        "pynput>=1.7.6",
        "requests>=2.32.3",
        "beautifulsoup4>=4.12.0",
        "lxml>=4.9.0",
        "duckduckgo-search>=5.3.0",
        "Pillow>=10.4.0",
        "mss>=9.0.1",
        "PyQt6>=6.6.0",
        "python-dotenv>=1.0.1",
    ],
    entry_points={
        "console_scripts": [
            "jarvis=main:main",
        ],
    },
)
