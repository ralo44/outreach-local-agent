from outreach_agent.prospeccion.normalizer import normalizar_telefono_mx


def test_normalizar_telefono_10_digitos():
    assert normalizar_telefono_mx("9991234567") == "+529991234567"


def test_normalizar_telefono_vacio():
    assert normalizar_telefono_mx(None) is None
