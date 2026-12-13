"""Simulador del sistema de inspección (cámara 1.660 fps · Jetson NVIDIA). Envía resultados firmados con token."""
import argparse
import random
from datetime import datetime, timezone

import requests


def enviar(url, token, payload):
    r = requests.post(
        f"{url}/api/v1/inspecciones/",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
        timeout=60,
    )
    print(r.status_code, payload.get("id_externo"), r.text)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--token", required=True)
    p.add_argument("--lote", default="LOTE-TREF-0417")
    p.add_argument("--batch", default="BATCH-TF-71")
    p.add_argument("--receta", default="REC-TREF-01")
    p.add_argument("--operador", default="operador_demo")
    p.add_argument("-n", type=int, default=5)
    p.add_argument("--errores", action="store_true", help="Envía también un duplicado (409), un incompleto (422) y un token inválido (401).")
    a = p.parse_args()
    base = random.randint(10000, 99999)  # nosec B311
    ultimo = None
    for k in range(a.n):
        ang = round(random.gauss(0, 1.1), 3)
        est = "APROBADO" if -1.5 <= ang <= 1.5 else "RECHAZADO"
        ultimo = dict(
            id_externo=f"SIM-{base}-{k}",
            lote_codigo=a.lote,
            batch_codigo=a.batch,
            receta_codigo=a.receta,
            fecha_hora=datetime.now(timezone.utc).isoformat(),
            medicion_angular=ang,
            estado_original=est,
            operador=a.operador,
            camara_fps=1660,
            dispositivo="Jetson-Orin-AZA",
        )
        enviar(a.url, a.token, ultimo)
    if a.errores and ultimo:
        print("--- duplicado (409)")
        enviar(a.url, a.token, ultimo)
        print("--- incompleto (422)")
        enviar(a.url, a.token, {"id_externo": "SIM-INCOMPLETO"})
        print("--- token inválido (401)")
        enviar(a.url, "token-invalido", ultimo)


if __name__ == "__main__":
    main()
