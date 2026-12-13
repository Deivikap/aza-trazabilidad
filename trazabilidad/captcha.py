"""CAPTCHA visual autohospedado (sin scripts ni servicios externos, 100% compatible con CSP estricta)."""
import base64
import hmac
import secrets

SESSION_KEY = "_aza_captcha_answer"
_RNG = secrets.SystemRandom()


def generar_captcha(request):
    """Genera un desafío aritmético de un solo uso y devuelve (data_uri_svg, texto_alternativo)."""
    a = _RNG.randint(2, 12)
    b = _RNG.randint(1, 9)
    op = _RNG.choice(["+", "-"])
    if op == "-" and b > a:
        a, b = b, a
    resp = a + b if op == "+" else a - b
    request.session[SESSION_KEY] = str(resp)
    expresion = f"{a} {op} {b} = ?"

    # SVG liviano con ruido geométrico suave (renderizado como <img> data:image/svg+xml;base64,...)
    lineas = []
    colores = ("#94a3b8", "#69a82f", "#0e4d92")
    for idx in range(4):
        x1 = _RNG.randint(5, 35)
        y1 = _RNG.randint(6, 42)
        x2 = _RNG.randint(145, 195)
        y2 = _RNG.randint(6, 42)
        lineas.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
            f'stroke="{colores[idx % len(colores)]}" stroke-width="1.2" opacity="0.45"/>'
        )
    rot = _RNG.randint(-4, 4)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="48" viewBox="0 0 200 48">'
        '<rect width="200" height="48" rx="6" fill="#f1f5f9" stroke="#cbd5e1"/>'
        + "".join(lineas)
        + f'<text x="100" y="31" text-anchor="middle" font-family="Consolas,monospace" '
          f'font-size="22" font-weight="700" fill="#0a2e52" transform="rotate({rot} 100 24)">{expresion}</text>'
        "</svg>"
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}", f"Verificación de seguridad: {expresion}"


def validar_captcha(request, valor: str) -> bool:
    """Valida la respuesta en tiempo constante y consume el desafío (un solo uso)."""
    esperado = request.session.pop(SESSION_KEY, None)
    if not esperado or not valor:
        return False
    return hmac.compare_digest(str(esperado).strip(), str(valor).strip())
