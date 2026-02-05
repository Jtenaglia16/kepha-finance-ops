from cryptography.fernet import Fernet

from app.config import get_settings


class TokenCrypto:
    def __init__(self) -> None:
        key = get_settings().token_encryption_key.encode()
        self._fernet = Fernet(key)

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt(self, ciphertext: str) -> str:
        return self._fernet.decrypt(ciphertext.encode()).decode()


token_crypto = TokenCrypto()
