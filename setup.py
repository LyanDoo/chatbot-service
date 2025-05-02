from setuptools import setup, find_packages

setup(
    name="chatbot_ai",
    version="0.1",
    packages=find_packages(),
    install_requires=[
        'pymilvus',
        'sentence-transformers',
        'requests',
        'reportlab'
    ]
)
