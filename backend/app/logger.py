import logging
import re
import os
import json
from datetime import datetime

class RedactingFormatter(logging.Formatter):
    def format(self, record):
        msg = super().format(record)
        
        # Redact JSON-like patterns
        # For simplicity, we redact basic key-value string/json structures
        # e.g., "password": "my_secret", "token": "ey..."
        msg = re.sub(
            r'("?(?:password|token|authorization|cookie|secret|credit_card|ssn)"?\s*[:=]\s*)("?[^",\}\s]+"?)([, \}\n]?)',
            r'\1"***REDACTED***"\3',
            msg,
            flags=re.IGNORECASE
        )
        
        # Redact query params in URLs (e.g. token=secret)
        msg = re.sub(
            r'((?:password|token|authorization|cookie|secret|credit_card|ssn)=)([^&]+)(&?)',
            r'\1***REDACTED***\3',
            msg,
            flags=re.IGNORECASE
        )
        
        return msg

def get_security_logger():
    logger = logging.getLogger("security")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        
        log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
        os.makedirs(log_dir, exist_ok=True)
        
        log_file = os.path.join(log_dir, "security_events.log")
        
        file_handler = logging.FileHandler(log_file)
        # Append-only file handler
        formatter = RedactingFormatter(
            '{"time": "%(asctime)s", "level": "%(levelname)s", "event": "%(message)s"}'
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
        # Also print to stdout for dev
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)
        
    return logger

sec_logger = get_security_logger()
