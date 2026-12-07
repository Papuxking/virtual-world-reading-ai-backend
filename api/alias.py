"""Espejo de ALIAS en scripts/UI/profile_hud.gd: si una lista cambia,
hay que cambiar también la otra para desbloquear los mismos alias.

Se desbloquean por puntos: la suma de los mejores puntajes de las 4 tipologías
(la cifra del HUD y del ranking, máximo 1200). Antes era por lecturas completadas,
pero quien aprobaba todo al primer intento solo leía 4 textos y no pasaba del
cuarto alias."""

ALIAS = [
    {"id": "intuicion", "nombre": "Intuición", "puntos": 0},
    {"id": "interes", "nombre": "Interés", "puntos": 100},
    {"id": "curiosidad", "nombre": "Curiosidad", "puntos": 250},
    {"id": "comprension", "nombre": "Comprensión", "puntos": 400},
    {"id": "perspectiva", "nombre": "Perspectiva", "puntos": 550},
    {"id": "perspicacia", "nombre": "Perspicacia", "puntos": 700},
    {"id": "sabiduria", "nombre": "Sabiduría", "puntos": 850},
    {"id": "conocimiento", "nombre": "Conocimiento", "puntos": 1000},
]

ALIAS_POR_ID = {alias["id"]: alias for alias in ALIAS}
