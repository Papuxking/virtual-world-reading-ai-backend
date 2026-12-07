"""Alta de un grupo desde su nómina: contraseñas por regla, entorno nuevo sin
activar, idempotente, y nada se toca sin --aplicar."""
import io

import openpyxl
import pytest

import alta_entorno as alta
from auth import verify_password
from helpers import crear_entorno, crear_usuario
from models import PlayerSlot, PlayerTypologyProgress, User, Workspace


def _nomina(filas):
    """Nómina con el formato de la ESPOCH: cabecera institucional y, debajo,
    la tabla No / Código / Cédula / Apellidos / Nombres / Correo."""
    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.append(["ESCUELA SUPERIOR POLITECNICA DE CHIMBORAZO"])
    hoja.append(["PERIODO:", None, "7 SEPTIEMBRE 2026 - 5 FEBRERO 2027"])
    hoja.append(["No", "Código", "Cédula", "Apellidos", "Nombres", "Correo"])
    for fila in filas:
        hoja.append(fila)
    datos = io.BytesIO()
    libro.save(datos)
    datos.seek(0)
    return datos


NOMINA = [
    (1, "3205", "015000702-9", "ABAD CHACON", "JOSEPH GAEL", "joseph.abad@espoch.edu.ec"),
    (2, "3217", "180571826-7", "TUZA PULLUTAXI", "MARIA DE LOS ANGELES", " Maria.Tuza@espoch.edu.ec "),
]


def test_contrasena_primer_apellido_y_cuatro_ultimos_digitos():
    assert alta.contrasena("ABAD CHACON", "015000702-9") == "Abad7029"
    assert alta.contrasena("MUÑOZ PEREZ", "0102030405") == "Muñoz0405"
    with pytest.raises(ValueError):
        alta.contrasena("DE LA CRUZ PEREZ", "015000702-9")  # ¿«De»? Que decida una persona
    with pytest.raises(ValueError):
        alta.contrasena("ABAD", "12-3")


def test_nombre_visible_como_los_demas_alumnos():
    assert alta.nombre_visible("JOSEPH GAEL", "ABAD CHACON") == "Joseph Gael Abad Chacon"
    assert alta.nombre_visible("MARIA DE LOS ANGELES", "TUZA PULLUTAXI") == "Maria de los Angeles Tuza Pullutaxi"


def test_leer_nomina_salta_la_cabecera_institucional():
    alumnos = alta.leer_nomina(_nomina(NOMINA))
    assert [a["email"] for a in alumnos] == ["joseph.abad@espoch.edu.ec", "maria.tuza@espoch.edu.ec"]
    assert alumnos[0]["password"] == "Abad7029"
    assert alumnos[1]["display_name"] == "Maria de los Angeles Tuza Pullutaxi"


class _Tuberia(io.RawIOBase):
    """Como sys.stdin.buffer con un fichero redirigido: tiene seek() pero no rebobina."""

    def __init__(self, datos):
        self._datos = datos

    def readable(self):
        return True

    def seekable(self):
        return False

    def readinto(self, b):
        trozo = self._datos.read(len(b))
        b[:len(trozo)] = trozo
        return len(trozo)


def test_leer_nomina_desde_la_entrada_estandar():
    alumnos = alta.leer_nomina(io.BufferedReader(_Tuberia(_nomina(NOMINA))))
    assert len(alumnos) == 2


def test_simulacro_no_toca_nada(db):
    resumen = alta.dar_de_alta(db, "Usabilidad - ESPOCH", alta.leer_nomina(_nomina(NOMINA)))
    assert resumen["crear"] == 2 and not resumen["aplicado"]
    db.rollback()
    assert db.query(Workspace).filter_by(name="Usabilidad - ESPOCH").count() == 0
    assert db.query(User).count() == 0


def test_alta_crea_entorno_inactivo_y_cuentas_listas(db):
    activo = crear_entorno(db, "Test", activo=True)
    alta.dar_de_alta(db, "Usabilidad - ESPOCH", alta.leer_nomina(_nomina(NOMINA)), aplicar=True)

    entorno = db.query(Workspace).filter_by(name="Usabilidad - ESPOCH").one()
    assert not entorno.is_active
    db.refresh(activo)
    assert activo.is_active  # el que estaba activo sigue activo
    joseph = db.query(User).filter_by(email="joseph.abad@espoch.edu.ec").one()
    assert joseph.workspace_id == entorno.id
    assert verify_password("Abad7029", joseph.hashed_password)
    assert not joseph.must_change_password  # la contraseña es la del listado
    assert joseph.display_name == "Joseph Gael Abad Chacon"
    assert db.query(PlayerSlot).filter_by(user_id=joseph.id, is_active=True).count() == 1
    assert db.query(PlayerTypologyProgress).filter_by(user_id=joseph.id).count() == 4


def test_alta_es_idempotente_y_no_cambia_claves(db):
    alumnos = alta.leer_nomina(_nomina(NOMINA))
    alta.dar_de_alta(db, "Usabilidad - ESPOCH", alumnos, aplicar=True)
    joseph = db.query(User).filter_by(email="joseph.abad@espoch.edu.ec").one()
    hash_antes = joseph.hashed_password

    resumen = alta.dar_de_alta(db, "Usabilidad - ESPOCH", alumnos, aplicar=True)
    assert resumen["crear"] == 0 and resumen["ya_estan"] == 2
    assert db.query(User).count() == 2
    db.refresh(joseph)
    assert joseph.hashed_password == hash_antes


def test_alta_no_usa_correos_de_administrador_ni_toca_otros_entornos(db):
    otro = crear_entorno(db, "Intervención")
    crear_usuario(db, email="joseph.abad@espoch.edu.ec", entorno=otro)
    crear_usuario(db, email="maria.tuza@espoch.edu.ec", admin=True)

    resumen = alta.dar_de_alta(db, "Usabilidad - ESPOCH", alta.leer_nomina(_nomina(NOMINA)), aplicar=True)
    assert resumen["crear"] == 1  # Joseph: misma persona, cuenta aparte en el entorno nuevo
    assert resumen["saltados"] == [("maria.tuza@espoch.edu.ec", "es el correo de un administrador")]
    assert db.query(User).filter_by(workspace_id=otro.id).count() == 1


def test_activar_deja_un_solo_entorno_activo(db):
    crear_entorno(db, "Test", activo=True)
    alta.dar_de_alta(db, "Usabilidad - ESPOCH", alta.leer_nomina(_nomina(NOMINA)), aplicar=True, activar=True)
    assert [e.name for e in db.query(Workspace).filter_by(is_active=True)] == ["Usabilidad - ESPOCH"]


def test_credenciales_en_excel(tmp_path):
    destino = tmp_path / "credenciales.xlsx"
    alta.escribir_credenciales(alta.leer_nomina(_nomina(NOMINA)), destino, "Usabilidad - ESPOCH")
    hoja = openpyxl.load_workbook(destino).active
    filas = [f for f in hoja.iter_rows(values_only=True) if f and f[0] in (1, 2)]
    assert filas[0][1:] == ("ABAD CHACON", "JOSEPH GAEL", "joseph.abad@espoch.edu.ec", "Abad7029")
    assert hoja.cell(row=1, column=1).font.name == "Arial"
