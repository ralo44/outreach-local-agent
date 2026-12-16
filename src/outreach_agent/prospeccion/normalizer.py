from typing import Optional


def normalizar_telefono_mx(telefono: Optional[str]) -> Optional[str]:
    if not telefono:
        return None
    digitos = "".join(ch for ch in telefono if ch.isdigit())
    if len(digitos) == 10:
        return f"+52{digitos}"
    if digitos.startswith("52") and len(digitos) == 12:
        return f"+{digitos}"
    return telefono.strip()
