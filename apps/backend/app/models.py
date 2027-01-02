from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship
from sqlalchemy.types import DECIMAL

from app.db.session import Base
from app.utils.timezone import get_mexico_now


def get_local_datetime():
    """Obtener datetime en zona horaria local del restaurante (aware)"""
    return get_mexico_now()


class Sucursal(Base):
    __tablename__ = "sucursales"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), nullable=False)
    direccion = Column(Text)

    # Relaciones
    usuarios = relationship("Usuario", back_populates="sucursal")
    pedidos = relationship("Pedido", back_populates="sucursal")
    gastos = relationship("Gasto", back_populates="sucursal")
    proveedores = relationship("Proveedor", back_populates="sucursal")


class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), nullable=False)
    rol = Column(
        String(20), nullable=False
    )  # 'cajero', 'cocina', 'administrador', 'compras', 'mesero'
    pin = Column(String(255), nullable=False)  # Hash del NIP (admins usan password como NIP)
    activo = Column(Boolean, default=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"))
    # Revocación selectiva de sesiones: un JWT con `iat` anterior a este valor
    # se rechaza en get_current_user, aunque no haya expirado todavía.
    sesiones_validas_desde = Column(DateTime(timezone=True), nullable=True)
    # Permisos independientes del portal del personal (VAL-289).
    # La migración conserva el acceso previamente asignado por rol.
    puede_cocina = Column(Boolean, nullable=False, default=False)
    puede_meseros = Column(Boolean, nullable=False, default=False)
    puede_caja = Column(Boolean, nullable=False, default=False)
    # Compras (gastos), inventario (conteos) y lista de compra son permisos
    # independientes entre sí: alguien puede ver la lista de compra sin poder
    # contar, o registrar gastos sin tocar inventario.
    puede_compras = Column(Boolean, nullable=False, default=False)
    puede_inventario = Column(Boolean, nullable=False, default=False)
    puede_lista_compras = Column(Boolean, nullable=False, default=False)

    # Relaciones
    sucursal = relationship("Sucursal", back_populates="usuarios")
    pedidos = relationship("Pedido", back_populates="usuario", foreign_keys="[Pedido.usuario_id]")
    registros_asistencia = relationship("RegistroAsistencia", back_populates="usuario")
    pagos_nomina = relationship("NominaDetalle", back_populates="usuario")


class Platillo(Base):
    __tablename__ = "platillos"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), nullable=False)
    descripcion = Column(Text)
    precio = Column(DECIMAL(8, 2), nullable=False)
    categoria = Column(String(50), nullable=False)
    kds_name = Column(String(50), nullable=True)  # Nombre corto para KDS
    estado = Column(String(20), default="disponible")  # 'disponible', 'no_disponible'

    # Relaciones
    articulos_pedido = relationship("ArticuloPedido", back_populates="platillo")


class Pedido(Base):
    __tablename__ = "pedidos"
    __table_args__ = (
        UniqueConstraint(
            "numero_display",
            "sucursal_id",
            "fecha_creacion",
            name="uq_numero_display_sucursal_fecha",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    numero_display = Column(
        String(10), nullable=False
    )  # Ej: "001", "002" (único por día y sucursal)
    nombre_cliente = Column(String(100))
    mesa = Column(
        String(10), nullable=True
    )  # Número de mesa para tipo_orden 'aqui' (11,12,13,14,15,21,22,23,24,25,31,32,33,34,35)
    total = Column(DECIMAL(8, 2), nullable=False)
    estado = Column(
        String(20), default="pendiente"
    )  # 'pendiente', 'preparando', 'listo', 'entregado', 'cuenta_solicitada', 'pagado'
    metodo_pago = Column(String(20))  # 'efectivo', 'tarjeta', 'transferencia'
    propina_efectivo = Column(DECIMAL(8, 2), default=0)
    propina_tarjeta = Column(DECIMAL(8, 2), default=0)
    propina_registrada_en = Column(DateTime(timezone=True), nullable=True)
    propina_registrada_por_id = Column(Integer, ForeignKey("usuarios.id"), nullable=True)
    tipo_orden = Column(String(20), default="aqui")  # 'aqui', 'llevar', 'uber_eats'
    fecha_creacion = Column(DateTime(timezone=True), default=get_local_datetime)
    fecha_pago = Column(DateTime(timezone=True), nullable=True)
    # Clave de idempotencia generada por el cliente: reintentar el POST no duplica el pedido
    client_request_id = Column(String(36), nullable=True, unique=True, index=True)
    parent_pedido_id = Column(Integer, ForeignKey("pedidos.id"), nullable=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"))
    turno_id = Column(Integer, ForeignKey("turnos.id"), nullable=True)

    # Relaciones
    sucursal = relationship("Sucursal", back_populates="pedidos")
    usuario = relationship("Usuario", back_populates="pedidos", foreign_keys=[usuario_id])
    turno = relationship("Turno", back_populates="pedidos")
    articulos_pedido = relationship("ArticuloPedido", back_populates="pedido")
    parent_pedido = relationship("Pedido", remote_side="[Pedido.id]", backref="cuentas_hijas")

    @property
    def usuario_nombre(self):
        return self.usuario.nombre if self.usuario else None


class ArticuloPedido(Base):
    __tablename__ = "articulos_pedido"
    __table_args__ = (
        # NULL no colisiona consigo mismo en Postgres (comportamiento estándar
        # de UNIQUE): los artículos sin client_request_id (creados fuera del
        # flujo idempotente) no se ven afectados. String(72) porque cada fila
        # guarda "<client_request_id>:<índice>" (ver agregar_articulos_pedido)
        # — un batch de varios artículos comparte el client_request_id del
        # request, así que la unicidad real es por posición dentro del batch.
        UniqueConstraint(
            "pedido_id", "client_request_id", name="uq_articulo_pedido_client_request_id"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    pedido_id = Column(Integer, ForeignKey("pedidos.id"), nullable=False)
    platillo_id = Column(Integer, ForeignKey("platillos.id"), nullable=False)
    cantidad = Column(Integer, nullable=False)
    precio_cobrado = Column(DECIMAL(8, 2), nullable=False)
    modificaciones = Column(Text)
    estado_item = Column(
        String(20), default="pendiente"
    )  # 'pendiente', 'preparando', 'listo', 'entregado'
    client_request_id = Column(String(72), nullable=True, index=True)

    # Relaciones
    pedido = relationship("Pedido", back_populates="articulos_pedido")
    platillo = relationship("Platillo", back_populates="articulos_pedido")


class Proveedor(Base):
    __tablename__ = "proveedores"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(150), nullable=False)
    telefono = Column(String(50))
    direccion = Column(Text)
    notas = Column(Text)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"))

    # Relaciones
    sucursal = relationship("Sucursal", back_populates="proveedores")
    gastos = relationship("Gasto", back_populates="proveedor")


class CategoriaArticulo(Base):
    __tablename__ = "categorias_articulo"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(80), nullable=False, unique=True)

    # Relaciones
    articulos = relationship("Articulo", back_populates="categoria")


class Articulo(Base):
    __tablename__ = "articulos"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(150), nullable=False)
    unidad = Column(String(20), nullable=False)
    costo_estandar = Column(DECIMAL(10, 2), nullable=False)
    categoria_id = Column(Integer, ForeignKey("categorias_articulo.id"), nullable=False)

    # Relaciones
    categoria = relationship("CategoriaArticulo", back_populates="articulos")
    detalles_gasto = relationship("GastoDetalle", back_populates="articulo")


class ConceptoGasto(Base):
    """Catálogo de gastos indirectos recurrentes (luz, gas, renta...)."""

    __tablename__ = "conceptos_gasto"
    __table_args__ = (UniqueConstraint("sucursal_id", "nombre", name="uq_concepto_gasto_nombre"),)

    id = Column(Integer, primary_key=True, index=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    nombre = Column(String(100), nullable=False)
    monto_tipico = Column(DECIMAL(10, 2))
    frecuencia = Column(String(20), nullable=False, server_default="mensual")
    dia_vencimiento = Column(Integer)
    # Solo para frecuencia "cada_n_dias" (p. ej. gas cada 21 días).
    intervalo_dias = Column(Integer)
    activo = Column(Boolean, nullable=False, default=True, server_default="true")


class Gasto(Base):
    __tablename__ = "gastos"

    id = Column(Integer, primary_key=True, index=True)
    # Nullable: la nómina no lleva proveedor (se paga a empleados).
    proveedor_id = Column(Integer, ForeignKey("proveedores.id"), nullable=True)
    tipo_gasto = Column(
        Enum("directo", "indirecto", "nomina", name="tipo_gasto_enum"),
        nullable=False,
    )
    metodo_pago = Column(
        Enum("efectivo", "tarjeta", name="metodo_pago_gasto_enum"),
        nullable=False,
    )
    descripcion = Column(String(255))
    folio = Column(String(100))
    subtotal = Column(DECIMAL(10, 2), nullable=False)
    total = Column(DECIMAL(10, 2), nullable=False)
    total_manual = Column(DECIMAL(10, 2))
    fecha_gasto = Column(DateTime(timezone=True), default=get_local_datetime)
    notas = Column(Text)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"))
    turno_id = Column(Integer, ForeignKey("turnos.id"), nullable=True)
    concepto_id = Column(Integer, ForeignKey("conceptos_gasto.id"), nullable=True, index=True)

    # Relaciones
    sucursal = relationship("Sucursal", back_populates="gastos")
    proveedor = relationship("Proveedor", back_populates="gastos")
    turno = relationship("Turno")
    concepto = relationship("ConceptoGasto")
    detalles = relationship("GastoDetalle", back_populates="gasto", cascade="all, delete-orphan")
    nomina_detalles = relationship(
        "NominaDetalle", back_populates="gasto", cascade="all, delete-orphan"
    )
    adjuntos = relationship(
        "GastoAdjunto",
        back_populates="gasto",
        cascade="all, delete-orphan",
        order_by="GastoAdjunto.id",
    )

    @property
    def num_adjuntos(self) -> int:
        return len(self.adjuntos)


class OperacionGasto(Base):
    """Registro durable de idempotencia; sobrevive al borrado del gasto."""

    __tablename__ = "operaciones_gasto"
    __table_args__ = (
        UniqueConstraint(
            "sucursal_id", "client_request_id", name="uq_operacion_gasto_sucursal_request"
        ),
    )
    id = Column(Integer, primary_key=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    client_request_id = Column(String(36), nullable=False)
    payload_hash = Column(String(64), nullable=False)
    gasto_id = Column(Integer, ForeignKey("gastos.id", ondelete="SET NULL"), nullable=True)
    gasto = relationship("Gasto", passive_deletes=True)


class GastoDetalle(Base):
    __tablename__ = "gasto_detalles"

    id = Column(Integer, primary_key=True, index=True)
    gasto_id = Column(Integer, ForeignKey("gastos.id", ondelete="CASCADE"))
    articulo_id = Column(Integer, ForeignKey("articulos.id"), nullable=False)
    cantidad = Column(Numeric(10, 2), nullable=False)
    precio_unitario = Column(DECIMAL(10, 2), nullable=False)
    subtotal_linea = Column(DECIMAL(10, 2), nullable=False)

    # Relaciones
    gasto = relationship("Gasto", back_populates="detalles")
    articulo = relationship("Articulo", back_populates="detalles_gasto")


class StorageBorrado(Base):
    """Outbox de limpieza independiente del gasto y de sus cascades."""

    __tablename__ = "storage_borrados"
    id = Column(Integer, primary_key=True)
    storage_key = Column(String(255), unique=True, nullable=False)
    intentos = Column(Integer, nullable=False, default=0)
    ultimo_error = Column(Text)
    proximo_intento = Column(DateTime(timezone=True), nullable=False, default=get_local_datetime)


class GastoAdjunto(Base):
    """Foto del ticket/factura de un gasto. El archivo vive en el storage
    (R2/disco) bajo `storage_key`; aquí solo la referencia y metadatos."""

    __tablename__ = "gasto_adjuntos"
    __table_args__ = (
        UniqueConstraint("gasto_id", "client_request_id", name="uq_adjunto_gasto_request"),
    )
    client_request_id = Column(String(36), nullable=True)
    payload_hash = Column(String(64), nullable=True)

    id = Column(Integer, primary_key=True, index=True)
    gasto_id = Column(Integer, ForeignKey("gastos.id", ondelete="CASCADE"), nullable=False)
    # Denormalizado para aislar por sucursal sin join en cada acceso al archivo.
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    storage_key = Column(String(255), nullable=False, unique=True)
    content_type = Column(String(50), nullable=False)
    size = Column(Integer, nullable=False)
    subido_por_id = Column(Integer, ForeignKey("usuarios.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_local_datetime, nullable=False)

    gasto = relationship("Gasto", back_populates="adjuntos")


class EmpleadoPago(Base):
    """Tarifas de un empleado (insumo del cálculo de nómina): pago por hora y por hora extra."""

    __tablename__ = "empleados_pago"

    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False, unique=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    tarifa_hora = Column(DECIMAL(10, 2), nullable=False)
    tarifa_hora_extra = Column(DECIMAL(10, 2), nullable=False)
    # Horas por día a partir de las cuales cada hora cuenta como extra.
    horas_jornada = Column(DECIMAL(4, 2), nullable=False, server_default="8")

    base_semanal = Column(DECIMAL(10, 2), nullable=True)
    base_diaria = Column(DECIMAL(10, 2), nullable=True)

    usuario = relationship("Usuario")


class HorarioEmpleado(Base):
    """Horario laboral esperado: un renglón por día de la semana que trabaja."""

    __tablename__ = "horarios_empleado"
    __table_args__ = (UniqueConstraint("usuario_id", "dia_semana", name="uq_horario_usuario_dia"),)

    id = Column(Integer, primary_key=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False, index=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    dia_semana = Column(Integer, nullable=False)  # 0 = lunes ... 6 = domingo
    hora_entrada = Column(Time, nullable=False)
    # Si es menor que la entrada, el turno termina al día siguiente (cocina nocturna).
    hora_salida = Column(Time, nullable=False)


class NominaPeriodo(Base):
    """Semana de nómina (martes a lunes). Borrador editable hasta que se paga."""

    __tablename__ = "nomina_periodos"
    __table_args__ = (
        UniqueConstraint("sucursal_id", "fecha_inicio", name="uq_nomina_periodo_sucursal_inicio"),
    )

    id = Column(Integer, primary_key=True, index=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    fecha_inicio = Column(Date, nullable=False)
    fecha_fin = Column(Date, nullable=False)
    estado = Column(
        String(10), nullable=False, default="borrador", server_default="borrador"
    )  # borrador | pagada
    pagado_en = Column(DateTime(timezone=True))
    pagado_por_id = Column(Integer, ForeignKey("usuarios.id"))

    lineas = relationship(
        "NominaLinea",
        back_populates="periodo",
        cascade="all, delete-orphan",
        order_by="NominaLinea.id",
    )


class NominaLinea(Base):
    """Cálculo de un empleado en un periodo; guarda el desglose como snapshot."""

    __tablename__ = "nomina_lineas"
    __table_args__ = (UniqueConstraint("periodo_id", "usuario_id", name="uq_nomina_linea_usuario"),)

    id = Column(Integer, primary_key=True)
    periodo_id = Column(
        Integer, ForeignKey("nomina_periodos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    dias_esperados = Column(Integer, nullable=False)
    dias_trabajados = Column(Integer, nullable=False)
    faltas = Column(Integer, nullable=False)
    horas_trabajadas = Column(DECIMAL(6, 2), nullable=False)
    horas_extra = Column(DECIMAL(5, 2), nullable=False)
    base = Column(DECIMAL(10, 2), nullable=False)
    extra_monto = Column(DECIMAL(10, 2), nullable=False)
    bonos = Column(DECIMAL(10, 2), nullable=False, default=0, server_default="0")
    descuentos = Column(DECIMAL(10, 2), nullable=False, default=0, server_default="0")
    total = Column(DECIMAL(10, 2), nullable=False)
    metodo_pago = Column(String(10), nullable=False, default="efectivo", server_default="efectivo")
    sale_de_caja = Column(Boolean, nullable=False, default=False, server_default="false")
    notas = Column(Text)
    gasto_id = Column(Integer, ForeignKey("gastos.id", ondelete="SET NULL"))
    # El admin corrigió horas a mano: recalcular desde asistencia no las pisa.
    horas_ajustadas = Column(Boolean, nullable=False, default=False, server_default="false")
    revision_nomina = Column(Text, nullable=True)
    retraso_residual = Column(DECIMAL(5, 2), nullable=True)
    descuento_retraso = Column(DECIMAL(10, 2), nullable=True)
    base_semanal_calculada = Column(DECIMAL(10, 2), nullable=True)
    base_diaria_calculada = Column(DECIMAL(10, 2), nullable=True)
    tarifa_hora_pagada = Column(DECIMAL(10, 2), nullable=True)
    tarifa_extra_pagada = Column(DECIMAL(10, 2), nullable=True)
    jornada_pagada = Column(DECIMAL(5, 2), nullable=True)

    periodo = relationship("NominaPeriodo", back_populates="lineas")
    usuario = relationship("Usuario")


class OperacionNomina(Base):
    """Resultado durable de una solicitud de pago de nómina."""

    __tablename__ = "operaciones_nomina"
    __table_args__ = (
        UniqueConstraint("sucursal_id", "client_request_id", name="uq_nomina_request"),
    )
    id = Column(Integer, primary_key=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    periodo_id = Column(Integer, ForeignKey("nomina_periodos.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    client_request_id = Column(String(36), nullable=False)
    payload_hash = Column(String(64), nullable=False)
    respuesta_json = Column(Text, nullable=False)


class NominaJornadaPagada(Base):
    """Vincula cada jornada liquidada a su gasto; impide pagarla dos veces."""

    __tablename__ = "nomina_jornadas_pagadas"
    __table_args__ = (UniqueConstraint("usuario_id", "fecha", name="uq_nomina_jornada_pagada"),)
    id = Column(Integer, primary_key=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    periodo_id = Column(Integer, ForeignKey("nomina_periodos.id"), nullable=False, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    registro_id = Column(
        Integer,
        ForeignKey("registros_asistencia.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    fecha = Column(Date, nullable=False)
    gasto_id = Column(Integer, ForeignKey("gastos.id", ondelete="RESTRICT"), nullable=False)


class NominaDetalle(Base):
    """Una línea de pago a un empleado dentro de una tanda de nómina (Gasto tipo='nomina')."""

    __tablename__ = "nomina_detalles"

    id = Column(Integer, primary_key=True, index=True)
    gasto_id = Column(Integer, ForeignKey("gastos.id", ondelete="CASCADE"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    monto = Column(DECIMAL(10, 2), nullable=False)
    notas = Column(Text, nullable=True)

    # Relaciones
    gasto = relationship("Gasto", back_populates="nomina_detalles")
    usuario = relationship("Usuario", back_populates="pagos_nomina")


class Turno(Base):
    __tablename__ = "turnos"

    id = Column(Integer, primary_key=True, index=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    fecha_apertura = Column(DateTime(timezone=True), default=get_local_datetime)
    fecha_cierre = Column(DateTime(timezone=True))
    estado = Column(String(10), default="abierto", nullable=False)  # 'abierto', 'cerrado'
    total_inicial = Column(DECIMAL(10, 2), nullable=False)
    total_final = Column(DECIMAL(10, 2))
    ventas_efectivo = Column(DECIMAL(10, 2))
    propinas_efectivo = Column(DECIMAL(10, 2))
    diferencia = Column(DECIMAL(10, 2), nullable=True)
    # Corte Uber Eats: pedidos entregados al repartidor durante el turno. Van
    # aparte del efectivo/tarjeta de terminal (el dinero llega por depósito a
    # tarjeta) y NUNCA entran en `diferencia` ni en el efectivo esperado.
    pedidos_uber = Column(Integer, nullable=False, default=0, server_default="0")
    ventas_uber = Column(DECIMAL(10, 2), nullable=False, default=0, server_default="0")
    observaciones = Column(Text)
    # True cuando reconciliar_jornada cerró este turno por quedar abierto de
    # una jornada anterior — en ese caso total_final/diferencia quedan NULL,
    # nunca se inventan cifras de caja.
    cerrado_automatico = Column(Boolean, nullable=False, default=False, server_default="false")

    # Relaciones
    sucursal = relationship("Sucursal")
    usuario = relationship("Usuario")
    pedidos = relationship("Pedido", back_populates="turno")
    denominaciones = relationship(
        "TurnoDenominacion", back_populates="turno", cascade="all, delete-orphan"
    )

    # Índices y constraints
    __table_args__ = (
        Index(
            "idx_turno_activo_sucursal",
            sucursal_id,
            unique=True,
            postgresql_where=estado == "abierto",
            sqlite_where=estado == "abierto",
        ),
        CheckConstraint("estado IN ('abierto', 'cerrado')", name="chk_turno_estado"),
    )


class TurnoDenominacion(Base):
    __tablename__ = "turno_denominaciones"

    id = Column(Integer, primary_key=True, index=True)
    turno_id = Column(Integer, ForeignKey("turnos.id", ondelete="CASCADE"), nullable=False)
    tipo = Column(String(10), nullable=False)  # 'inicial', 'final'
    denominacion = Column(Integer, nullable=False)  # 1000, 500, 200, 100, 50, 20, 10, 5, 2, 1
    cantidad = Column(Integer, nullable=False, default=0)
    subtotal = Column(DECIMAL(10, 2), nullable=False)

    # Relaciones
    turno = relationship("Turno", back_populates="denominaciones")

    # Índices y constraints
    __table_args__ = (
        UniqueConstraint("turno_id", "tipo", "denominacion", name="uq_turno_tipo_denominacion"),
        CheckConstraint("tipo IN ('inicial', 'final')", name="chk_turno_denominacion_tipo"),
        CheckConstraint(
            "denominacion IN (1000, 500, 200, 100, 50, 20, 10, 5, 2, 1)",
            name="chk_turno_denominacion_valor",
        ),
        CheckConstraint("cantidad >= 0", name="chk_turno_denominacion_cantidad"),
        CheckConstraint("subtotal >= 0", name="chk_turno_denominacion_subtotal"),
    )


class RegistroAsistencia(Base):
    __tablename__ = "registros_asistencia"

    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    fecha_entrada = Column(DateTime(timezone=True), nullable=False, default=get_local_datetime)
    fecha_salida = Column(DateTime(timezone=True), nullable=True)
    notas = Column(Text, nullable=True)
    # True cuando reconciliar_jornada cerró este registro por quedar abierto
    # de una jornada anterior (nunca lo hace el toggle de /auth/asistencia).
    cierre_automatico = Column(Boolean, nullable=False, default=False, server_default="false")
    # True mientras un admin no confirme la hora real de salida vía
    # PATCH /asistencia/{id}/confirmar-salida — mientras tanto, fuera de nómina.
    requiere_revision = Column(Boolean, nullable=False, default=False, server_default="false")
    # Estimado por reconciliar_jornada (entrada + MAX_HORAS_JORNADA, acotado al
    # fin de la jornada de entrada). Nunca se usa como fecha_salida real.
    fecha_salida_estimada = Column(DateTime(timezone=True), nullable=True)
    cierre_por_nomina_en = Column(DateTime(timezone=True), nullable=True)

    # Relaciones
    usuario = relationship("Usuario", back_populates="registros_asistencia")


class AutorizacionPin(Base):
    """Auditoría de acciones sensibles autorizadas con PIN de administrador.

    No hay cajero fijo: la sesión de caja la comparte cualquier mesero de
    confianza, así que el rol de la sesión ya no basta para saber quién
    autorizó qué. Cada fila registra quién ejecutó la acción y qué
    administrador la autorizó con su PIN (aunque no se elige de una lista —
    se guarda cuál hash hizo match).
    """

    __tablename__ = "autorizaciones_pin"

    id = Column(Integer, primary_key=True, index=True)
    accion = Column(String(50), nullable=False)
    ejecutado_por_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    autorizado_por_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    pedido_id = Column(Integer, ForeignKey("pedidos.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=get_local_datetime)


class AccesoAnaliticas(Base):
    """Autorización corta, revocable y atada a una sesión y administrador."""

    __tablename__ = "accesos_analiticas"

    id = Column(Integer, primary_key=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    sesion_hash = Column(String(64), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    autorizador_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    expira_en = Column(DateTime(timezone=True), nullable=False)
    revocado_en = Column(DateTime(timezone=True))


class KdsDevice(Base):
    """Credencial de larga duración para una pantalla KDS (TV de cocina).

    Separada del JWT de usuario: el token se emite una vez desde /admin y vive
    en el localStorage del navegador de la TV indefinidamente, sin forzar
    re-login diario. Scope de solo lectura, atado a una sucursal — nunca
    hereda permisos de escritura de un usuario.
    """

    __tablename__ = "kds_devices"

    id = Column(Integer, primary_key=True, index=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    nombre = Column(String(100), nullable=False)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    creado_por_id = Column(Integer, ForeignKey("usuarios.id"), nullable=True)
    creado_en = Column(DateTime(timezone=True), nullable=False, default=get_local_datetime)
    ultimo_uso_en = Column(DateTime(timezone=True), nullable=True)
    revocado_en = Column(DateTime(timezone=True), nullable=True)

    sucursal = relationship("Sucursal")


class InventarioCategoria(Base):
    """Categorías del conteo; independientes de las categorías de compras."""

    __tablename__ = "inventario_categorias"
    __table_args__ = (
        UniqueConstraint("id", "sucursal_id", name="uq_inventario_categoria_sucursal"),
    )
    id = Column(Integer, primary_key=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    nombre = Column(String(80), nullable=False)


class InventarioArticulo(Base):
    """Configuración local de un artículo para conteos, sin saldo implícito."""

    __tablename__ = "inventario_articulos"
    __table_args__ = (
        UniqueConstraint("sucursal_id", "articulo_id", name="uq_inventario_articulo_sucursal"),
        ForeignKeyConstraint(
            ["categoria_id", "sucursal_id"],
            ["inventario_categorias.id", "inventario_categorias.sucursal_id"],
            name="fk_inventario_articulo_categoria",
        ),
        CheckConstraint("minimo IS NULL OR minimo >= 0", name="ck_inventario_minimo"),
        CheckConstraint("objetivo IS NULL OR objetivo >= 0", name="ck_inventario_objetivo"),
    )
    id = Column(Integer, primary_key=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False, index=True)
    articulo_id = Column(Integer, ForeignKey("articulos.id"), nullable=True)
    nombre = Column(String(150), nullable=False)
    alias = Column(String(150))
    categoria_id = Column(Integer, nullable=False)
    unidad = Column(String(20), nullable=False)
    minimo = Column(Numeric(12, 3))
    objetivo = Column(Numeric(12, 3))
    proveedor_id = Column(Integer, ForeignKey("proveedores.id"))
    activo = Column(Boolean, nullable=False, default=True, server_default="true")


for _modelo, _indice in (
    (InventarioCategoria, "uq_inventario_categoria_nombre"),
    (InventarioArticulo, "uq_inventario_articulo_nombre"),
):
    Index(_indice, _modelo.sucursal_id, func.lower(_modelo.nombre), unique=True)


class InventarioConteo(Base):
    __tablename__ = "inventario_conteos"
    __table_args__ = (
        UniqueConstraint("sucursal_id", "client_request_id", name="uq_conteo_request"),
    )
    id = Column(Integer, primary_key=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    client_request_id = Column(String(36), nullable=False)
    fecha = Column(DateTime(timezone=True), nullable=False, default=get_local_datetime)
    cerrado = Column(Boolean, nullable=False, default=False, server_default="false")


class InventarioInicioSolicitud(Base):
    __tablename__ = "inventario_inicio_solicitudes"
    __table_args__ = (
        UniqueConstraint("sucursal_id", "client_request_id", name="uq_inventario_inicio_solicitud"),
    )
    id = Column(Integer, primary_key=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    conteo_id = Column(Integer, ForeignKey("inventario_conteos.id"), nullable=False)
    client_request_id = Column(String(36), nullable=False)


class InventarioListaCompra(Base):
    __tablename__ = "inventario_listas_compra"

    id = Column(Integer, primary_key=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False, index=True)
    conteo_id = Column(Integer, ForeignKey("inventario_conteos.id"), nullable=False, unique=True)
    fecha = Column(DateTime(timezone=True), nullable=False, default=get_local_datetime)
    articulos = Column(JSON, nullable=False)


class InventarioLectura(Base):
    """Lecturas inmutables: una corrección agrega un registro, no sobrescribe."""

    __tablename__ = "inventario_lecturas"
    __table_args__ = (
        UniqueConstraint("conteo_id", "client_request_id", name="uq_lectura_request"),
        CheckConstraint("cantidad IS NULL OR cantidad >= 0", name="ck_lectura_cantidad"),
        CheckConstraint(
            "estado IS NULL OR estado IN ('suficiente', 'pedir', 'urgente')",
            name="ck_lectura_estado",
        ),
        CheckConstraint("(cantidad IS NULL) <> (estado IS NULL)", name="ck_lectura_valor"),
    )
    id = Column(Integer, primary_key=True)
    conteo_id = Column(Integer, ForeignKey("inventario_conteos.id"), nullable=False, index=True)
    inventario_articulo_id = Column(Integer, ForeignKey("inventario_articulos.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    client_request_id = Column(String(36), nullable=False)
    cantidad = Column(Numeric(12, 3))
    estado = Column(String(20))
    unidad = Column(String(20), nullable=False)
    fecha = Column(DateTime(timezone=True), nullable=False, default=get_local_datetime)
