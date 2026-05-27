# -*- coding: utf-8 -*-
# @Time    : 2026/5/17 17:12
# @Author  : lwc
# @File    : myaes.py
# @Description :

import base64
import hashlib
from cryptography.fernet import Fernet

# 你自定义的固定密码
MY_PASSWORD = "ncjx"

def encrypt_with_password(text):
    key = hashlib.sha256(MY_PASSWORD.encode()).digest()
    safe_key = base64.urlsafe_b64encode(key)
    return Fernet(safe_key).encrypt(text.encode()).decode()

def decrypt_with_password(token):
    key = hashlib.sha256(MY_PASSWORD.encode()).digest()
    safe_key = base64.urlsafe_b64encode(key)
    return Fernet(safe_key).decrypt(token.encode()).decode()

if __name__ == '__main__':
    enc = encrypt_with_password("sk-a9fd2b9fc3974e87a69491b4ffb06fcd")
    print("加密结果:", enc)
    print("解密结果:", decrypt_with_password(enc))