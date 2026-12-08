"""Las notas, resaltados y subrayados del libro llegan al detalle del jugador."""
from helpers import cabeceras, crear_lectura, crear_usuario


def _guardar(client, jugador, lectura, contenido, tipo=None):
    datos = {'reading_id': lectura.id, 'note_content': contenido}
    if tipo is not None:
        datos['note_type'] = tipo
    return client.post('/progress/notes', headers=cabeceras(jugador), json=datos)


def test_las_notas_del_libro_se_guardan_y_se_ven_en_el_dashboard(client, db):
    jugador, _slot = crear_usuario(db)
    admin, _ = crear_usuario(db, email='admin@test.com', admin=True)
    lectura = crear_lectura(db)
    # Lo mismo que manda el juego: la página va dentro del texto.
    assert _guardar(client, jugador, lectura, 'Pág. 1 — idea principal').status_code == 201
    assert _guardar(client, jugador, lectura, 'Resaltado · Pág. 1 — el zorro', 'annotation').status_code == 201
    assert _guardar(client, jugador, lectura, 'Subrayado · Pág. 2 — la uva', 'margin_note').status_code == 201

    detalle = client.get(f'/admin/players/{jugador.id}', headers=cabeceras(admin))
    assert detalle.status_code == 200
    tipos = sorted(n['note_type'] for n in detalle.json()['notes'])
    assert tipos == ['annotation', 'free_text', 'margin_note']


def test_un_tipo_de_nota_no_valido_da_422_y_no_500(client, db):
    jugador, _slot = crear_usuario(db)
    lectura = crear_lectura(db)
    respuesta = _guardar(client, jugador, lectura, 'texto', 'Pág. 1')
    assert respuesta.status_code == 422
