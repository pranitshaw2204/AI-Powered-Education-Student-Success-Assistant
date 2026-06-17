import os
import base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from typing import Optional

# Load key from environment
db_key_b64 = os.environ.get("DB_ENCRYPTION_KEY")
_aesgcm = None

if db_key_b64:
    try:
        key_bytes = base64.b64decode(db_key_b64)
        if len(key_bytes) == 32:
            _aesgcm = AESGCM(key_bytes)
    except Exception as e:
        print(f"Error loading encryption key: {e}")

def encrypt_text(text: Optional[str]) -> Optional[str]:
    """Encrypts plaintext using AES-256-GCM. Returns base64 encoded ciphertext with prepended nonce."""
    if not text or not _aesgcm:
        return text
    
    # Generate 12-byte nonce (standard for GCM)
    nonce = os.urandom(12)
    ciphertext = _aesgcm.encrypt(nonce, text.encode('utf-8'), None)
    
    # Prepend nonce to ciphertext and base64 encode
    encrypted_payload = base64.b64encode(nonce + ciphertext).decode('utf-8')
    return encrypted_payload

def decrypt_text(encrypted_payload: Optional[str]) -> Optional[str]:
    """Decrypts base64 encoded payload using AES-256-GCM."""
    if not encrypted_payload or not _aesgcm:
        return encrypted_payload
        
    try:
        data = base64.b64decode(encrypted_payload)
        # Nonce is first 12 bytes
        nonce = data[:12]
        ciphertext = data[12:]
        
        plaintext = _aesgcm.decrypt(nonce, ciphertext, None)
        return plaintext.decode('utf-8')
    except Exception:
        # If decryption fails (e.g. it wasn't encrypted to begin with during migration), return original
        return encrypted_payload
