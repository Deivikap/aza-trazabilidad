"""Respaldo y verificación lógica autenticada (HMAC-SHA256) para el despliegue Cloud (Supabase PostgreSQL + MongoDB Atlas).

Uso:
  python deploy/backup_cloud.py --salida ./respaldo_cloud.json.gz --clave "$BACKUP_PASSPHRASE"
  python deploy/backup_cloud.py --verificar ./respaldo_cloud.json.gz --clave "$BACKUP_PASSPHRASE"
"""
import argparse
import gzip
import hashlib
import hmac
import json
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "aza.settings")


def _hmac_archivo(ruta: Path, clave: str) -> str:
    k = hashlib.sha256(f"aza-cloud-backup:{clave}".encode("utf-8")).digest()
    mac = hmac.new(k, digestmod=hashlib.sha256)
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(65536), b""):
            mac.update(bloque)
    return mac.hexdigest()


def crear_respaldo(salida: Path, clave: str):
    import django
    django.setup()
    from django.core import serializers
    from trazabilidad import mongo
    from trazabilidad.models import (
        Alarma, AlertaSeguridad, Batch, CambioEstadoOperacional,
        ConfiguracionSeguridad, EventoAuditoria, Inspeccion, Lote, Observacion, Receta,
    )

    modelos = [Receta, Lote, Batch, Inspeccion, Observacion, Alarma, AlertaSeguridad,
               CambioEstadoOperacional, ConfiguracionSeguridad, EventoAuditoria]
    sql_dump = {}
    for m in modelos:
        sql_dump[m._meta.label] = json.loads(serializers.serialize("json", m.objects.all()))

    mongo_docs = list(mongo.coleccion().find({}, {"_id": 0}))
    paquete = {
        "version": "v4.0.0",
        "sql_conteo": {k: len(v) for k, v in sql_dump.items()},
        "mongo_conteo": len(mongo_docs),
        "sql": sql_dump,
        "mongodb": mongo_docs,
    }
    with gzip.open(salida, "wt", encoding="utf-8") as gz:
        json.dump(paquete, gz, ensure_ascii=False, default=str)

    tag = _hmac_archivo(salida, clave)
    salida.with_suffix(salida.suffix + ".hmac").write_text(tag, encoding="utf-8")
    print(f"Respaldo cloud OK: {salida} ({salida.stat().st_size} bytes)")
    print(f"Conteo SQL: {paquete['sql_conteo']} | MongoDB: {paquete['mongo_conteo']} docs")
    print(f"HMAC-SHA256: {tag}")


def verificar_respaldo(ruta: Path, clave: str):
    hmac_file = ruta.with_suffix(ruta.suffix + ".hmac")
    if not hmac_file.exists():
        raise SystemExit("ERROR: falta el archivo .hmac de autenticación criptográfica.")
    esperado = hmac_file.read_text(encoding="utf-8").strip()
    calculado = _hmac_archivo(ruta, clave)
    if not hmac.compare_digest(esperado, calculado):
        raise SystemExit("ERROR CRÍTICO: HMAC-SHA256 inválido (archivo alterado o clave incorrecta).")
    with gzip.open(ruta, "rt", encoding="utf-8") as gz:
        paquete = json.load(gz)
    print(f"Verificación HMAC-SHA256 OK | Versión: {paquete.get('version')}")
    print(f"Integridad lógica OK | SQL: {paquete.get('sql_conteo')} | MongoDB: {paquete.get('mongo_conteo')} docs")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--salida", type=Path)
    p.add_argument("--verificar", type=Path)
    p.add_argument("--clave", default=os.environ.get("BACKUP_PASSPHRASE", ""))
    a = p.parse_args()
    if not a.clave:
        raise SystemExit("Define --clave o la variable BACKUP_PASSPHRASE.")
    if a.verificar:
        verificar_respaldo(a.verificar, a.clave)
    elif a.salida:
        crear_respaldo(a.salida, a.clave)
    else:
        raise SystemExit("Indica --salida o --verificar.")


if __name__ == "__main__":
    main()
