import secrets

def generate() -> str:
    return secrets.token_hex(32)


if __name__ == "__main__":
    print(generate())
