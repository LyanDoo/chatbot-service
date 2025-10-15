from dataclasses import dataclass
from dotenv import load_dotenv
from pydantic import SecretStr
from pathlib import Path
import logging.config
import os

load_dotenv()
MILVUS_HOST = os.getenv("MILVUS_HOST","localhost")
MILVUS_PORT = os.getenv("MILVUS_PORT", "19530")

@dataclass
class Config:
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "")
    MILVUS_URI: str = f"http://{MILVUS_HOST}:{MILVUS_PORT}"
    MILVUS_COLLECTION_NAME: str = os.getenv('MILVUS_COLLECTION_NAME', 'produk')
    USE_CUDA: bool = os.getenv("USE_CUDA", "false").lower() == "true"
    OPENROUTER_API_KEY: SecretStr = SecretStr(os.getenv("OPENROUTER_API_KEY", ""))
    BASE_URL: str = os.getenv("BASE_URL", "https://openrouter.ai/api/v1")
    MODEL: str = os.getenv("MODEL", "openai/gpt-5-nano")

# Create logs directory
os.makedirs('logs', exist_ok=True)

LOGGING_CONFIG = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        },
        'detailed': {
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(module)s - %(funcName)s - %(message)s'
        }
    },
    'handlers': {
        'console': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'standard',
            'stream': 'ext://sys.stdout'
        },
        'console_error': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'standard',
            'stream': 'ext://sys.stderr'
        },
        'file_info': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'formatter': 'standard',
            'filename': Path('logs/app.log'),
            'maxBytes': 10485760,  # 10MB
            'backupCount': 5
        },
        'file_error': {
            'level': 'ERROR',
            'class': 'logging.handlers.RotatingFileHandler',
            'formatter': 'detailed',
            'filename': Path('logs/error.log'),
            'maxBytes': 10485760,
            'backupCount': 5
        },
        'database_file': {
            'level': 'DEBUG',
            'class': 'logging.handlers.RotatingFileHandler',
            'formatter': 'detailed',
            'filename': 'logs/database.log',
            'maxBytes': 5242880,  # 5MB
            'backupCount': 3
        },
        'main_file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'formatter': 'standard',
            'filename': Path('logs/main.log'),
            'maxBytes': 10485760,  # 10MB
            'backupCount': 5
        },
    },
    'loggers': {
        '': {  # Root logger
            'handlers': [ 'file_info', 'file_error', 'console_error'],
            'level': 'INFO',
            'propagate': False
        },
        'main': {
            'handlers': ['file_info', 'file_error', 'console_error'],
            'level': 'INFO',
            'propagate': False
        },
        'ai_assistant': {
            'handlers': ['file_info', 'file_error', 'console_error'],
            'level': 'INFO',
            'propagate': False
        },
        'cart': {
            'handlers': ['file_info', 'file_error', 'console_error'],
            'level': 'INFO',
            'propagate': False
        },
        'invoice_generator': {
            'handlers': ['file_info', 'file_error', 'console_error'],
            'level': 'INFO',
            'propagate': False
        },
        'database': {
            'handlers': ['file_info', 'file_error', 'console_error'],
            'level': 'INFO',
            'propagate': False
        },
        'whatsapp': {
            'handlers': ['file_info', 'file_error', 'console_error'],
            'level': 'INFO',
            'propagate': False
        },
        'message_manager': {
            'handlers': ['file_info', 'file_error', 'console_error'],
            'level': 'INFO',
            'propagate': False
        },
        'api_backend': {
            'handlers': ['file_info', 'file_error', 'console_error'],
            'level': 'INFO',
            'propagate': False
        },
        'vision_utils': {
            'handlers': ['file_info', 'file_error', 'console_error'],
            'level': 'INFO',
            'propagate': False
        }
    }
}

def setup_logging():
    logging.config.dictConfig(LOGGING_CONFIG)