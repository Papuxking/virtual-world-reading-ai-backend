"""
schemas.py — Schemas Pydantic para validación de request/response
Incluye schemas de lecturas, autenticación, progreso y administración.
"""
from datetime import datetime
from typing import Dict, List, Optional, Literal
from pydantic import BaseModel, Field, EmailStr, field_validator, model_serializer

from workspaces import PALETA


# ── Tipologías válidas ───────────────────────────────────────────────────────

# Tipologías que la API acepta al CREAR lecturas (POST /readings y
# /sync/reading de LecturaIA). Conserva Instructivo para no romper esa
# sincronización. Las tipologías del JUEGO están en game_rules.DIFFICULTY_ORDER.
VALID_TYPOLOGIES = [
    "Descriptivo",
    "Narrativo",
    "Argumentativo",
    "Expositivo",
    "Instructivo",
]

VALID_COMPREHENSION_LEVELS = [
    "Literal",
    "Inferencial",
    "Critico",
]


# ── Schemas de Lectura (retrocompatibles) ────────────────────────────────────

class ReadingCreate(BaseModel):
    """Schema para crear una nueva lectura."""
    title: str = Field(..., min_length=1, max_length=255, examples=["Baños de Agua Santa"])
    typology: str = Field(..., examples=["Descriptivo"])
    type: Optional[str] = Field(None, max_length=100, examples=["Texto descriptivo geográfico-cultural"])
    content: str = Field(..., min_length=100, max_length=50000,
                         examples=["Texto de la lectura con al menos 100 caracteres..."])

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Mi lectura descriptiva",
                "typology": "Descriptivo",
                "type": "Texto descriptivo",
                "content": "Contenido de la lectura que debe tener al menos cien caracteres para ser aceptado por la validación del sistema de lecturas del mundo virtual."
            }
        }


class ReadingUpdate(BaseModel):
    """Schema para actualizar una lectura (campos opcionales)."""
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    typology: Optional[str] = None
    type: Optional[str] = Field(None, max_length=100)
    content: Optional[str] = Field(None, min_length=100, max_length=50000)


class ReadingResponse(BaseModel):
    """Schema de respuesta para una lectura individual (retrocompatible)."""
    id: int
    title: str
    typology: str
    type: Optional[str] = None
    content: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PaginatedReadings(BaseModel):
    """Schema de respuesta paginada para listar lecturas."""
    items: List[ReadingResponse]
    total: int
    page: int
    per_page: int
    pages: int


# ── Schemas de Preguntas y Respuestas ────────────────────────────────────────

class AnswerResponse(BaseModel):
    """Opción de respuesta (A, B, C o D)."""
    letter: str
    answer_text: str

    class Config:
        from_attributes = True


class QuestionResponse(BaseModel):
    """Pregunta de comprensión lectora con sus opciones."""
    id: int
    question_number: int
    comprehension_level: str
    question_text: str
    answers: List[AnswerResponse]
    # Solo con VW_DEBUG_ANSWERS=1 (modo debug local); si no, el campo no aparece.
    correct_answer: Optional[str] = None

    class Config:
        from_attributes = True

    @model_serializer(mode='wrap')
    def _sin_respuesta_vacia(self, handler):
        data = handler(self)
        if data.get('correct_answer') is None:
            data.pop('correct_answer', None)
        return data


class ReadingFullResponse(BaseModel):
    attempt_id: Optional[str] = None
    """Lectura completa con todas sus preguntas y respuestas (para caché local)."""
    id: int
    title: str
    typology: str
    type: Optional[str] = None
    content: str
    created_at: datetime
    updated_at: datetime
    questions: List[QuestionResponse]

    class Config:
        from_attributes = True


# ── Schemas de Autenticación ─────────────────────────────────────────────────

class UserRegister(BaseModel):
    """Schema para registrar un nuevo usuario."""
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    display_name: str = Field(..., min_length=1, max_length=100)
    character: str = Field(default="male")

    class Config:
        json_schema_extra = {
            "example": {
                "email": "alumno1@test.com",
                "password": "Test1234!",
                "display_name": "Alumno 1",
                "character": "male",
            }
        }


class UserLogin(BaseModel):
    """Schema para iniciar sesión."""
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    """Schema de respuesta con datos del usuario (sin contraseña)."""
    id: int
    email: str
    display_name: str
    character: str
    is_active: bool
    is_admin: bool
    must_change_password: bool = False
    session_version: int = 1
    created_at: datetime
    last_login_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    """Schema de respuesta tras login exitoso."""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
    must_change_password: bool = False


# ── Schemas de Gestión de Slots y Catálogos ───────────────────────────────────

class PlayerSlotResponse(BaseModel):
    """Schema de respuesta para un slot de jugador."""
    id: int
    user_id: int
    slot_number: int
    label: str
    is_active: bool
    created_at: datetime
    created_by: Optional[int] = None
    total_score: int = 0
    total_sessions: int = 0
    total_achievements: int = 0
    last_played_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PlayerSlotCreate(BaseModel):
    """Schema para crear un nuevo slot de jugador."""
    label: str = Field(..., min_length=1, max_length=50, examples=["Intento 2"])


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    """Schema para cambiar la contraseña del jugador."""
    new_password: str = Field(..., min_length=8, max_length=128)


class AchievementCatalogResponse(BaseModel):
    """Schema de respuesta para un logro del catálogo global."""
    id: str
    name: str
    description: str
    how_to_unlock: str
    category: str
    icon: str
    medal_name: str
    medal_tier: str
    medal_description: Optional[str] = None
    medal_image_path: Optional[str] = None
    display_order: int
    is_active: bool

    class Config:
        from_attributes = True


class AchievementCatalogUpdate(BaseModel):
    """Schema para actualizar un logro del catálogo."""
    name: Optional[str] = None
    description: Optional[str] = None
    how_to_unlock: Optional[str] = None
    category: Optional[str] = None
    icon: Optional[str] = None
    medal_name: Optional[str] = None
    medal_tier: Optional[str] = None
    medal_description: Optional[str] = None
    display_order: Optional[int] = None
    is_active: Optional[bool] = None


# ── Schemas de Progreso del Jugador ──────────────────────────────────────────

class PlayerAnswerCreate(BaseModel):
    """Schema para registrar una respuesta individual."""
    question_id: int
    comprehension_level: str
    selected_answer: str = Field(..., max_length=1)
    correct_answer: str = Field(..., max_length=1)
    is_correct: bool
    points_earned: int = 0
    penalty_applied: int = 0
    response_time_ms: Optional[int] = None


class SessionToolCreate(BaseModel):
    """Schema para registrar uso de herramienta."""
    tool_name: str = Field(..., max_length=30)
    was_used: bool
    usage_count: int = Field(0, ge=0, le=10000)
    duration_seconds: Optional[int] = Field(None, ge=0, le=86400)


class ReadingAnswerSubmit(BaseModel):
    reading_id: int = Field(gt=0)
    question_id: int = Field(gt=0)
    selected_answer: Literal["A", "B", "C", "D"]
    attempt_id: Optional[str] = Field(None, max_length=36)


class SessionCreate(BaseModel):
    attempt_id: Optional[str] = Field(None, max_length=36)
    """Schema para registrar una sesión completada desde Godot."""
    reading_id: int
    typology: str
    session_score: int
    reading_time_seconds: Optional[int] = Field(None, ge=0, le=86400)
    total_time_seconds: Optional[int] = Field(None, ge=0, le=86400)
    is_perfect: bool = False
    correct_count: int = 0
    incorrect_count: int = 0
    tool_bonus: int = 0
    answers: List[PlayerAnswerCreate] = Field(default_factory=list, max_length=6)
    tools: List[SessionToolCreate] = Field(default_factory=list, max_length=3)

    @field_validator("tools")
    @classmethod
    def valid_tools(cls, values):
        names = [t.tool_name for t in values]
        if len(set(names)) != len(names) or not set(names).issubset({"highlight", "underline", "notes"}):
            raise ValueError("Herramientas desconocidas o repetidas")
        return values

    class Config:
        json_schema_extra = {
            "example": {
                "reading_id": 1,
                "typology": "Narrativo",
                "session_score": 180,
                "reading_time_seconds": 245,
                "total_time_seconds": 480,
                "is_perfect": False,
                "correct_count": 4,
                "incorrect_count": 2,
                "tool_bonus": 40,
                "answers": [
                    {
                        "question_id": 1,
                        "comprehension_level": "Literal",
                        "selected_answer": "B",
                        "correct_answer": "B",
                        "is_correct": True,
                        "points_earned": 10,
                    }
                ],
                "tools": [
                    {"tool_name": "highlight", "was_used": True, "usage_count": 3},
                    {"tool_name": "underline", "was_used": True, "usage_count": 1},
                    {"tool_name": "notes", "was_used": False, "usage_count": 0},
                ],
            }
        }


class NoteCreate(BaseModel):
    """Schema para guardar una nota del jugador."""
    reading_id: int
    session_id: Optional[int] = None
    note_content: str = Field(..., min_length=1, max_length=10000)
    # La base solo admite estos tres (CHECK en player_notes). Cualquier otro
    # valor, como el «Pág. 1» que mandaba el juego, rompía el INSERT con un 500
    # y la nota se perdía sin aviso; ahora se rechaza con un 422 claro.
    note_type: Literal["free_text", "annotation", "margin_note"] = "free_text"


class AchievementCreate(BaseModel):
    """Schema para registrar un logro desbloqueado."""
    achievement_id: str = Field(..., max_length=50)
    achievement_name: str = Field(..., max_length=100)


# ── Schemas de Respuesta de Progreso ─────────────────────────────────────────

class PlayerAnswerResponse(BaseModel):
    """Respuesta individual en una sesión."""
    id: int
    question_id: int
    comprehension_level: str
    selected_answer: str
    correct_answer: str
    is_correct: bool
    points_earned: int
    penalty_applied: int
    response_time_ms: Optional[int] = None
    answered_at: datetime

    class Config:
        from_attributes = True


class SessionToolResponse(BaseModel):
    """Herramienta usada en una sesión."""
    tool_name: str
    was_used: bool
    usage_count: int
    duration_seconds: Optional[int] = None

    class Config:
        from_attributes = True


class SessionResponse(BaseModel):
    """Respuesta de una sesión completada."""
    id: int
    user_id: int
    reading_id: int
    typology: str
    session_score: int
    reading_time_seconds: Optional[int] = None
    total_time_seconds: Optional[int] = None
    is_perfect: bool
    correct_count: int
    incorrect_count: int
    tool_bonus: int
    started_at: datetime
    completed_at: datetime
    answers: List[PlayerAnswerResponse] = []
    tools: List[SessionToolResponse] = []

    class Config:
        from_attributes = True


class NoteResponse(BaseModel):
    """Respuesta de una nota del jugador."""
    id: int
    user_id: int
    reading_id: int
    session_id: Optional[int] = None
    note_content: str
    note_type: str
    created_at: datetime
    reading_title: Optional[str] = None

    class Config:
        from_attributes = True


class AchievementResponse(BaseModel):
    """Logro desbloqueado."""
    id: int
    achievement_id: str
    achievement_name: str
    unlocked_at: datetime

    class Config:
        from_attributes = True


class AchievementFullResponse(BaseModel):
    """Schema de respuesta para un logro del catálogo completo cruzado con su estado de desbloqueo."""
    id: str
    name: str
    description: str
    how_to_unlock: str
    category: str
    icon: str
    medal_name: str
    medal_tier: str
    medal_description: Optional[str] = None
    medal_image_path: Optional[str] = None
    medal_placeholder_emoji: Optional[str] = "🏅"
    is_unlocked: bool
    unlocked_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TypologyProgressResponse(BaseModel):
    """Progreso en una tipología específica."""
    typology: str
    best_score: int
    total_sessions: int
    perfect_sessions: int
    is_unlocked: bool
    # Lecturas terminadas que cuentan para el máximo de intentos (game_rules).
    attempts_used: int = 0
    first_completed_at: Optional[datetime] = None
    last_played_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PlayerProgressResponse(BaseModel):
    """Progreso completo del jugador (respuesta de GET /progress/me)."""
    user: UserResponse
    active_slot_id: Optional[int] = None
    total_score: int
    # Intentos por tipología y si ya se agotaron en alguna sin aprobarla: con el
    # juego terminado el alumno sigue entrando, pero no puede avanzar.
    max_attempts: int = 5
    game_over: bool = False
    typology_progress: List[TypologyProgressResponse]
    achievements: List[AchievementResponse]
    recent_sessions: List[SessionResponse] = []
    # Respuestas correctas acumuladas por nivel. El juego las
    # restaura al iniciar sesión: sin ellas, los logros de las Estrellas solo
    # contaban los aciertos de una misma partida.
    correct_by_level: Dict[str, int] = {}


# ── Schemas de Administración ────────────────────────────────────────────────

class PlayerSummary(BaseModel):
    """Resumen de un jugador para la vista general del dashboard."""
    id: int
    email: str
    display_name: str
    character: str
    is_active: bool
    total_score: int = 0
    total_sessions: int = 0
    total_achievements: int = 0
    # Medallas por desempeño (medallas.py): no son los logros.
    total_medals: int = 0
    last_played_at: Optional[datetime] = None
    created_at: datetime
    # Agotó los intentos de una tipología sin aprobarla (ya no puede avanzar).
    game_over: bool = False

    class Config:
        from_attributes = True


class AdminStatsResponse(BaseModel):
    """Estadísticas globales para el dashboard."""
    total_players: int
    active_players: int
    total_sessions: int
    total_points: int
    total_achievements: int
    total_medals: int = 0
    average_accuracy: float
    sessions_by_typology: dict
    activity_last_7_days: List[dict]


class ResetTypologyRequest(BaseModel):
    """Schema para reiniciar progreso de una tipología (y superiores)."""
    typology: str = Field(..., description="Tipología desde la cual reiniciar (incluida)")
    confirm_email: str = Field(..., description="Email del jugador para confirmar")
    confirm_delete: bool = Field(..., description="El admin debe confirmar explícitamente la eliminación")


class ResetAllRequest(BaseModel):
    """Schema para reiniciar todo el progreso de un jugador."""
    confirm_email: str = Field(..., description="Email del jugador para confirmar")
    confirm_delete: bool = Field(..., description="El admin debe confirmar explícitamente la eliminación")


# ── Schemas del Módulo Logros y Medallas (Dashboard Admin) ───────────────────

class MedalImageHistoryResponse(BaseModel):
    """Entrada del historial de imágenes de una medalla."""
    id: int
    achievement_id: str
    image_path: str
    original_filename: Optional[str] = None
    file_size_bytes: Optional[int] = None
    uploaded_by: Optional[int] = None
    uploader_name: Optional[str] = None
    uploaded_at: datetime
    is_current: bool

    class Config:
        from_attributes = True


class AchievementDashboardItem(BaseModel):
    """Logro/medalla enriquecido con estadísticas de desbloqueo para el dashboard."""
    id: str
    name: str
    description: str
    how_to_unlock: str
    category: str
    icon: str
    medal_name: str
    medal_tier: str
    medal_description: Optional[str] = None
    medal_image_path: Optional[str] = None
    medal_placeholder_emoji: Optional[str] = "🏅"
    display_order: int
    is_active: bool
    # Estadísticas de desbloqueo
    unlock_count: int = 0
    total_players: int = 0
    unlock_percentage: float = 0.0
    # Estado para un jugador específico (si se filtra por player_id)
    is_unlocked_by_player: Optional[bool] = None
    unlocked_at_by_player: Optional[datetime] = None

    class Config:
        from_attributes = True


class AchievementPlayerInfo(BaseModel):
    """Info de un jugador que posee un logro."""
    user_id: int
    display_name: str
    email: str
    character: str
    slot_number: int
    slot_label: str
    unlocked_at: datetime

    class Config:
        from_attributes = True


class AchievementDetailResponse(BaseModel):
    """Detalle completo de un logro/medalla para la vista de detalle."""
    id: str
    name: str
    description: str
    how_to_unlock: str
    category: str
    icon: str
    medal_name: str
    medal_tier: str
    medal_description: Optional[str] = None
    medal_image_path: Optional[str] = None
    medal_placeholder_emoji: Optional[str] = "🏅"
    display_order: int
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    # Estadísticas
    unlock_count: int = 0
    total_players: int = 0
    unlock_percentage: float = 0.0
    # Jugadores que lo poseen
    players: List[AchievementPlayerInfo] = []
    # Historial de imágenes
    image_history: List[MedalImageHistoryResponse] = []

    class Config:
        from_attributes = True


class AchievementStatsResponse(BaseModel):
    """Estadísticas globales de logros y medallas para el dashboard."""
    total_achievements: int
    total_active: int
    total_unlocks: int
    unique_players_with_unlocks: int
    average_unlock_percentage: float
    distribution_by_category: dict  # {"progreso": 3, "maestría": 4, ...}
    distribution_by_tier: dict  # {"bronce": 2, "plata": 3, ...}
    top_unlocked: List[dict]  # [{id, name, icon, unlock_count, percentage}, ...]
    least_unlocked: List[dict]


# ── Schemas de Interacciones NPC ─────────────────────────────────────────────

class NpcInteractionCreate(BaseModel):
    """Schema para registrar una interacción con un NPC."""
    npc_type: str = Field(..., max_length=30, description="Tipo de NPC: 'robot' o 'sabio'")
    session_id: Optional[int] = None
    reading_id: Optional[int] = None
    # Texto de la conversación. Opcionales: un juego viejo no los manda.
    user_message: Optional[str] = Field(None, max_length=4000)
    assistant_reply: Optional[str] = Field(None, max_length=8000)


class NpcInteractionResponse(BaseModel):
    """Respuesta de una interacción registrada."""
    id: int
    npc_type: str
    created_at: datetime

    class Config:
        from_attributes = True


# ── Schemas de Leaderboard ───────────────────────────────────────────────────

class VitrinaSeleccion(BaseModel):
    tipo: Literal["logro", "medalla"]
    id: str


class PerfilJugador(BaseModel):
    alias: Optional[str] = None
    vitrina: List[VitrinaSeleccion] = Field(default_factory=list, max_length=3)

    @field_validator("vitrina")
    @classmethod
    def sin_repetidos(cls, elementos):
        claves = [(elemento.tipo, elemento.id) for elemento in elementos]
        if len(claves) != len(set(claves)):
            raise ValueError("La vitrina no permite elementos repetidos")
        return elementos


class VitrinaItem(VitrinaSeleccion):
    nombre: str
    emoji: str
    tier: Optional[str] = None
    imagen: Optional[str] = None


class LeaderboardEntry(BaseModel):
    """Entrada individual del leaderboard."""
    rank: int
    display_name: str
    character: str
    total_score: int
    total_achievements: int
    alias: Optional[str] = None
    vitrina: List[VitrinaItem] = Field(default_factory=list)


class LeaderboardResponse(BaseModel):
    """Respuesta completa del leaderboard."""
    players: List[LeaderboardEntry]
    updated_at: datetime


# ── Schemas de Métricas Avanzadas ────────────────────────────────────────────

class MetricPlayerReadingTime(BaseModel):
    """Tiempo de lectura por jugador."""
    player_id: int
    display_name: str
    avg_reading_time: float
    avg_total_time: float
    total_sessions: int


class MetricTypologyReadingTime(BaseModel):
    """Tiempo de lectura por tipología."""
    typology: str
    avg_reading_time: float
    avg_total_time: float
    total_sessions: int


class MetricsReadingTimeResponse(BaseModel):
    """Respuesta de métricas de tiempo de lectura."""
    avg_reading_time: float
    avg_total_time: float
    total_sessions: int
    by_player: List[MetricPlayerReadingTime]
    by_typology: List[MetricTypologyReadingTime]


class MetricPlayerAnswers(BaseModel):
    """Respuestas correctas/incorrectas por jugador."""
    player_id: int
    display_name: str
    total_correct: int
    total_incorrect: int
    accuracy: float


class MetricLevelAnswers(BaseModel):
    """Respuestas por nivel de comprensión."""
    level: str
    total_correct: int
    total_incorrect: int
    accuracy: float


class MetricsAnswersResponse(BaseModel):
    """Respuesta de métricas de respuestas."""
    total_correct: int
    total_incorrect: int
    overall_accuracy: float
    by_player: List[MetricPlayerAnswers]
    by_level: List[MetricLevelAnswers]


class MetricQuestionAttempt(BaseModel):
    """Intentos por pregunta."""
    question_id: int
    question_text: str
    reading_title: str
    typology: str
    comprehension_level: str
    total_attempts: int
    correct_count: int
    incorrect_count: int
    correct_rate: float


class MetricsQuestionAttemptsResponse(BaseModel):
    """Respuesta de métricas de intentos por pregunta."""
    questions: List[MetricQuestionAttempt]
    total_questions: int


class MetricNpcPlayer(BaseModel):
    """Interacciones NPC por jugador."""
    player_id: int
    display_name: str
    robot_interactions: int
    sabio_interactions: int
    total_interactions: int


class MetricsNpcInteractionsResponse(BaseModel):
    """Respuesta de métricas de interacciones NPC."""
    total_robot: int
    total_sabio: int
    total_all: int
    by_player: List[MetricNpcPlayer]


class NpcConversationMessage(BaseModel):
    """Una pregunta del jugador al asistente IA y la respuesta que recibió."""
    id: int
    npc_type: str
    reading_id: Optional[int] = None
    reading_title: Optional[str] = None
    typology: Optional[str] = None
    user_message: Optional[str] = None
    assistant_reply: Optional[str] = None
    created_at: Optional[datetime] = None


class MedalResponse(BaseModel):
    """Medalla por desempeño (medallas.py). tier es None mientras está bloqueada."""
    id: str
    name: str
    description: str
    how_to_unlock: str
    emoji: str
    imagen: Optional[str] = None
    typology: Optional[str] = None
    is_unlocked: bool
    tier: Optional[str] = None
    attempts: Optional[int] = None


class MetricToolUsage(BaseModel):
    """Uso de una herramienta."""
    tool_name: str
    total_sessions: int
    times_used: int
    usage_rate: float


class MetricsToolUsageResponse(BaseModel):
    """Respuesta de métricas de uso de herramientas."""
    tools: List[MetricToolUsage]
    total_sessions: int


# ── Schemas de Lectura Activa (Progreso en curso) ────────────────────────────

class ActiveReadingSave(BaseModel):
    """Schema para guardar/actualizar la lectura activa del jugador."""
    reading_id: int
    typology: str = Field(..., max_length=50)
    current_level_index: int = 0
    current_question_index: int = 0
    reading_completed: bool = False
    session_score: int = 0
    results_json: str = Field("[]", max_length=25000)
    tools_used_json: str = Field('{"highlight":false,"underline":false,"notes":false}', max_length=512)
    reading_start_time: str = Field("0", max_length=50)
    # Segundos acumulados hasta este guardado (los clientes antiguos no los mandan).
    reading_seconds: int = Field(0, ge=0)
    total_seconds: int = Field(0, ge=0)

    class Config:
        json_schema_extra = {
            "example": {
                "reading_id": 42,
                "typology": "Narrativo",
                "current_level_index": 1,
                "current_question_index": 0,
                "reading_completed": True,
                "session_score": 45,
                "results_json": '[{"level":"Literal","question_id":1,"correct":true}]',
                "tools_used_json": '{"highlight":true,"underline":false,"notes":false}',
                "reading_start_time": "12345.67",
            }
        }


class ActiveReadingResponse(BaseModel):
    attempt_id: Optional[str] = None
    """Schema de respuesta para la lectura activa del jugador."""
    id: int
    reading_id: int
    typology: str
    current_level_index: int
    current_question_index: int
    reading_completed: bool
    session_score: int
    results_json: str
    tools_used_json: str
    reading_start_time: str
    reading_seconds: int = 0
    total_seconds: int = 0
    created_at: datetime
    updated_at: datetime
    expires_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── Entornos de trabajo ──────────────────────────────────────────────────────

def _nombre_de_entorno(valor: str) -> str:
    valor = valor.strip()
    if not 1 <= len(valor) <= 40:
        raise ValueError("El nombre debe tener entre 1 y 40 caracteres")
    return valor


def _color_de_entorno(valor: str) -> str:
    if valor not in PALETA:
        raise ValueError(f"El color debe ser uno de {list(PALETA)}")
    return valor


class WorkspaceCreate(BaseModel):
    """Entorno nuevo: nace inactivo."""
    name: str
    color: str

    @field_validator("name")
    @classmethod
    def _nombre(cls, valor: str) -> str:
        return _nombre_de_entorno(valor)

    @field_validator("color")
    @classmethod
    def _color(cls, valor: str) -> str:
        return _color_de_entorno(valor)


class WorkspaceUpdate(BaseModel):
    """Cambios de un entorno: nombre, color o los dos."""
    name: Optional[str] = None
    color: Optional[str] = None

    @field_validator("name")
    @classmethod
    def _nombre(cls, valor: Optional[str]) -> Optional[str]:
        return None if valor is None else _nombre_de_entorno(valor)

    @field_validator("color")
    @classmethod
    def _color(cls, valor: Optional[str]) -> Optional[str]:
        return None if valor is None else _color_de_entorno(valor)


class WorkspaceResponse(BaseModel):
    """Un entorno con cuántas cuentas de jugador tiene."""
    id: int
    name: str
    color: str
    is_active: bool
    player_count: int = 0
    created_at: Optional[datetime] = None


class PlayerToAdd(BaseModel):
    """Un jugador que el admin agrega: el correo se valida uno a uno en el
    endpoint, para decir cuál falló sin rechazar la lista entera."""
    email: str
    display_name: Optional[str] = None


class PlayersAddRequest(BaseModel):
    players: List[PlayerToAdd] = Field(..., min_length=1, max_length=200)


class PlayerAdded(BaseModel):
    id: int
    email: str
    display_name: str
    # Solo viaja en esta respuesta: no se guarda en claro en ningún sitio.
    temp_password: str


class PlayerSkipped(BaseModel):
    email: str
    reason: str


class PlayersAddResult(BaseModel):
    created: List[PlayerAdded]
    skipped: List[PlayerSkipped]


# ── Schemas de la zona de cómics (jugador) ───────────────────────────────────

class ComicProgressSave(BaseModel):
    """Schema para guardar la página en la que va el jugador en un episodio."""
    last_page: int = Field(..., ge=0)
    finished: bool = False


class ComicProgressResponse(BaseModel):
    """Progreso del jugador en un episodio."""
    episode_id: str
    last_page: int
    finished: bool
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ComicProgressList(BaseModel):
    """Progreso de todos los episodios del slot activo y visitas a la sala."""
    episodios: List[ComicProgressResponse]
    visitas: int


class ComicVisitResponse(BaseModel):
    """Total de visitas del slot activo a la sala de cómics."""
    visitas: int


# ── Schemas de la zona de cómics (dashboard) ─────────────────────────────────

class ComicEpisodioTop(BaseModel):
    """Episodio y cuántos alumnos del entorno lo han abierto."""
    episode_id: str
    lecturas: int


class ComicResumenResponse(BaseModel):
    """Embudo de la recompensa: desbloquearon, entraron a la sala, leyeron."""
    desbloquearon: int
    entraron: int
    lectores: int
    episodios_top: List[ComicEpisodioTop]


class ComicJugadorResponse(BaseModel):
    """Lectura de un alumno en la zona de cómics."""
    player_id: int
    display_name: str
    email: str
    episodios_terminados: int
    paginas_leidas: int
    ultima_visita: Optional[datetime] = None


# ── Encuesta obligatoria SUS + TAM ───────────────────────────────────────────

class TechnologySurveySubmit(BaseModel):
    """Los 22 valores crudos del instrumento, sin preguntas opcionales."""
    sus: List[int] = Field(..., min_length=10, max_length=10)
    tam_usefulness: List[int] = Field(..., min_length=6, max_length=6)
    tam_ease: List[int] = Field(..., min_length=6, max_length=6)

    @field_validator("sus")
    @classmethod
    def validar_sus(cls, valores):
        if any(v < 1 or v > 5 for v in valores):
            raise ValueError("Cada respuesta SUS debe estar entre 1 y 5")
        return valores

    @field_validator("tam_usefulness", "tam_ease")
    @classmethod
    def validar_tam(cls, valores):
        if any(v < 1 or v > 7 for v in valores):
            raise ValueError("Cada respuesta TAM debe estar entre 1 y 7")
        return valores


class TechnologySurveyStatus(BaseModel):
    completed: bool
    submitted_at: Optional[datetime] = None


class TechnologySurveyResult(TechnologySurveyStatus):
    instrument_version: str = "sus10_tam12_v1"
    sus_score: Optional[float] = None
    tam_usefulness_score: Optional[float] = None
    tam_ease_score: Optional[float] = None


class TechnologySurveyAdminRow(BaseModel):
    player_id: int
    display_name: str
    email: str
    slot_number: int
    slot_label: str
    instrument_version: str
    sus: List[int]
    tam_usefulness: List[int]
    tam_ease: List[int]
    sus_score: float
    tam_usefulness_score: float
    tam_ease_score: float
    submitted_at: datetime


class TechnologySurveyAdminSummary(BaseModel):
    eligible_slots: int
    responses: int
    response_rate: float
    sus_average: Optional[float] = None
    tam_usefulness_average: Optional[float] = None
    tam_ease_average: Optional[float] = None
    item_distributions: Dict[str, List[int]]
