"""
alta_entorno.py — Da de alta a un grupo de estudiantes desde su nómina, en un
entorno propio, con contraseñas que el docente puede repartir.

Contraseña de cada estudiante: su primer apellido + los 4 últimos dígitos de
su cédula (ABAD CHACON, 015000702-9 -> Abad7029). Como la fija el listado, el
juego no les pide cambiarla al entrar.

Se ejecuta dentro del contenedor de la API, con la nómina por la entrada
estándar (el contenedor es de solo lectura y así no queda copia dentro):

    docker exec -i -w /app <api> python alta_entorno.py \\
        --entorno "Usabilidad - ESPOCH" < NOMINA.xlsx            # simulacro
    ... --aplicar                                                 # escribe
    ... --aplicar --activar      # además lo deja como el único entorno activo

Es idempotente: quien ya tiene cuenta en ese entorno se salta (y su
contraseña no se toca). El entorno se crea sin activar salvo con --activar.

El listado de credenciales (Excel) se genera aparte, sin base de datos:

    python alta_entorno.py --credenciales salida.xlsx --entorno "..." < NOMINA.xlsx
"""
from __future__ import annotations

import argparse
import io
import re
import sys
import unicodedata
from pathlib import Path

# Las palabras que no se capitalizan dentro de un nombre («Maria de los Angeles»).
PARTICULAS = {"de", "del", "la", "las", "los", "y", "san", "santa"}


def contrasena(apellidos: str, cedula: str) -> str:
    """Primer apellido con mayúscula inicial + 4 últimos dígitos de la cédula."""
    palabras = str(apellidos).split()
    if not palabras or palabras[0].lower() in PARTICULAS:
        # «DE LA CRUZ»: ¿«De», «Delacruz»? La regla no lo dice; que decida una persona.
        raise ValueError(f"primer apellido ambiguo: {apellidos!r}")
    digitos = re.sub(r"\D", "", str(cedula))
    if len(digitos) < 4:
        raise ValueError(f"cédula sin 4 dígitos: {cedula!r}")
    return palabras[0].capitalize() + digitos[-4:]


def nombre_visible(nombres: str, apellidos: str) -> str:
    """«Nombres Apellidos» con mayúscula inicial, como el resto de alumnos."""
    palabras = f"{nombres} {apellidos}".split()
    return " ".join(
        p.lower() if i > 0 and p.lower() in PARTICULAS else p.capitalize()
        for i, p in enumerate(palabras)
    )


def _clave_columna(texto) -> str:
    sin_tildes = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return sin_tildes.strip().lower()


def leer_nomina(fichero) -> list[dict]:
    """Alumnos de la nómina: busca la fila de cabecera (Cédula, Apellidos,
    Nombres, Correo) bajo los datos institucionales y lee hasta el final."""
    import openpyxl

    # La entrada estándar tiene seek() pero no se puede rebobinar, y un .xlsx es
    # un zip que se lee desde el final.
    if hasattr(fichero, "read") and not fichero.seekable():
        fichero = io.BytesIO(fichero.read())
    hoja = openpyxl.load_workbook(fichero, read_only=True, data_only=True).worksheets[0]
    columnas = None
    alumnos = []
    for fila in hoja.iter_rows(values_only=True):
        if columnas is None:
            claves = [_clave_columna(v) for v in fila]
            if {"cedula", "apellidos", "nombres", "correo"} <= set(claves):
                columnas = {c: claves.index(c) for c in ("no", "cedula", "apellidos", "nombres", "correo") if c in claves}
            continue
        correo = str(fila[columnas["correo"]] or "").strip().lower()
        if not correo:
            continue
        apellidos = str(fila[columnas["apellidos"]]).strip()
        nombres = str(fila[columnas["nombres"]]).strip()
        cedula = str(fila[columnas["cedula"]]).strip()
        alumnos.append({
            "no": fila[columnas["no"]] if "no" in columnas else len(alumnos) + 1,
            "apellidos": apellidos,
            "nombres": nombres,
            "email": correo,
            "display_name": nombre_visible(nombres, apellidos)[:100],
            "password": contrasena(apellidos, cedula),
        })
    if columnas is None:
        raise ValueError("no encuentro la cabecera Cédula / Apellidos / Nombres / Correo")
    return alumnos


def dar_de_alta(db, nombre_entorno: str, alumnos: list[dict], *, color: str | None = None,
                aplicar: bool = False, activar: bool = False) -> dict:
    """Crea (si falta) el entorno y las cuentas que no existan. Sin aplicar
    solo cuenta lo que haría. Devuelve el resumen."""
    from email_validator import EmailNotValidError, validate_email
    from sqlalchemy import func

    from models import User, Workspace
    from workspaces import PALETA, crear_jugador, entorno_activo, es_correo_de_admin

    entorno = db.query(Workspace).filter(func.lower(Workspace.name) == nombre_entorno.lower()).first()
    existentes = set()
    if entorno is not None:
        existentes = {e for (e,) in db.query(User.email).filter(User.workspace_id == entorno.id)}

    nuevos, ya_estan, saltados, vistos = [], [], [], set()
    for a in alumnos:
        try:
            correo = validate_email(a["email"], check_deliverability=False).normalized.lower()
        except EmailNotValidError:
            saltados.append((a["email"], "el correo no es válido"))
            continue
        if correo in vistos:
            saltados.append((correo, "está repetido en la nómina"))
        elif correo in existentes:
            ya_estan.append(correo)
        elif es_correo_de_admin(db, correo):
            saltados.append((correo, "es el correo de un administrador"))
        else:
            nuevos.append({**a, "email": correo})
        vistos.add(correo)

    resumen = {
        "entorno": nombre_entorno, "entorno_existe": entorno is not None,
        "crear": len(nuevos), "ya_estan": len(ya_estan), "saltados": saltados,
        "aplicado": False,
    }
    if not aplicar:
        return resumen

    if entorno is None:
        usados = {c for (c,) in db.query(Workspace.color)}
        color = color or next((c for c in PALETA if c not in usados), PALETA[0])
        entorno = Workspace(name=nombre_entorno, color=color, is_active=False)
        db.add(entorno)
        db.flush()
    for a in nuevos:
        crear_jugador(
            db, workspace_id=entorno.id, email=a["email"], display_name=a["display_name"],
            password=a["password"], must_change_password=False,
        )
    if activar and not entorno.is_active:
        activo = entorno_activo(db)
        if activo is not None:
            activo.is_active = False
            db.flush()  # el índice único admite un solo activo a la vez
        entorno.is_active = True
    db.commit()
    resumen.update(aplicado=True, activo=entorno.is_active,
                   total=db.query(User).filter(User.workspace_id == entorno.id).count())
    return resumen


def escribir_credenciales(alumnos: list[dict], destino, nombre_entorno: str) -> None:
    """Listado para repartir: No, Apellidos, Nombres, Correo y Contraseña."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Credenciales"
    fuente = "Arial"
    hoja["A1"] = f"Credenciales de acceso al juego — entorno «{nombre_entorno}»"
    hoja["A1"].font = Font(name=fuente, size=14, bold=True)
    hoja["A2"] = ("Cada estudiante entra con su correo institucional. Contraseña: primer "
                  "apellido + los 4 últimos dígitos de la cédula (distingue mayúsculas).")
    hoja["A2"].font = Font(name=fuente, size=10, italic=True, color="555555")
    cabecera = ["No", "Apellidos", "Nombres", "Correo", "Contraseña"]
    fila_cabecera = 4
    fino = Side(style="thin", color="BFBFBF")
    borde = Border(left=fino, right=fino, top=fino, bottom=fino)
    for col, texto in enumerate(cabecera, start=1):
        celda = hoja.cell(row=fila_cabecera, column=col, value=texto)
        celda.font = Font(name=fuente, size=11, bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="1F4E78")
        celda.alignment = Alignment(horizontal="center", vertical="center")
        celda.border = borde
    for i, a in enumerate(alumnos):
        valores = [a["no"], a["apellidos"], a["nombres"], a["email"], a["password"]]
        for col, valor in enumerate(valores, start=1):
            celda = hoja.cell(row=fila_cabecera + 1 + i, column=col, value=valor)
            celda.font = Font(name=fuente, size=11, bold=(col == 5))
            celda.border = borde
            celda.alignment = Alignment(horizontal="center" if col in (1, 5) else "left", vertical="center")
            if i % 2:
                celda.fill = PatternFill("solid", fgColor="EEF3F8")
    for letra, ancho in zip("ABCDE", (6, 26, 30, 38, 16)):
        hoja.column_dimensions[letra].width = ancho
    hoja.freeze_panes = hoja.cell(row=fila_cabecera + 1, column=1)
    hoja.print_title_rows = f"{fila_cabecera}:{fila_cabecera}"
    hoja.page_setup.orientation = "landscape"
    hoja.page_setup.fitToWidth = 1
    hoja.page_setup.fitToHeight = 0
    hoja.sheet_properties.pageSetUpPr.fitToPage = True
    libro.save(destino)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entorno", required=True, help="nombre del entorno (se crea si no existe)")
    ap.add_argument("--nomina", default="-", help="nómina .xlsx (por defecto, la entrada estándar)")
    ap.add_argument("--color", help="color del entorno (#rrggbb); por defecto, uno libre de la paleta")
    ap.add_argument("--aplicar", action="store_true", help="escribe en la base (sin esto solo simula)")
    ap.add_argument("--activar", action="store_true", help="deja este entorno como el único activo")
    ap.add_argument("--credenciales", help="solo genera el Excel de credenciales en esta ruta")
    args = ap.parse_args()

    alumnos = leer_nomina(sys.stdin.buffer if args.nomina == "-" else Path(args.nomina))
    if args.credenciales:
        escribir_credenciales(alumnos, args.credenciales, args.entorno)
        print(f"Escrito {args.credenciales} ({len(alumnos)} estudiantes)")
        return 0

    from database import SessionLocal

    db = SessionLocal()
    try:
        r = dar_de_alta(db, args.entorno, alumnos, color=args.color, aplicar=args.aplicar, activar=args.activar)
    finally:
        db.close()
    print(f"Entorno '{r['entorno']}': {'ya existe' if r['entorno_existe'] else 'se crea (sin activar)' if not args.activar else 'se crea y se activa'}")
    print(f"Estudiantes en la nómina: {len(alumnos)}")
    print(f"  se crean            : {r['crear']}")
    print(f"  ya tenían cuenta    : {r['ya_estan']}")
    for correo, motivo in r["saltados"]:
        print(f"  saltado {correo}: {motivo}")
    if not r["aplicado"]:
        print("\nSIMULACRO. No se ha tocado nada. Añade --aplicar.")
    else:
        print(f"\nHecho: {r['total']} cuentas en el entorno; activo: {'sí' if r['activo'] else 'no'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
