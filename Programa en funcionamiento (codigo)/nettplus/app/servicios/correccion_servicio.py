"""SERVICIO · Registrar correcciones de marcación (Sprint 4 · SCRUM-42, RF-05-5).

Reglas:
- Tres acciones: AGREGAR (p. ej. una salida olvidada), MODIFICAR (fecha, hora o tipo) y ANULAR.
- El motivo es obligatorio (máximo 500 caracteres).
- La marcación original que vino de Z-BioTime nunca se borra ni se modifica: cada corrección es una
  fila nueva en `correcciones_marcacion` y la vista `marcaciones_vigentes` muestra la última versión.
- Solo se puede corregir a colaboradores del alcance del usuario (el Jefe de área, solo su área).
- No puede quedar otra marcación vigente del mismo colaborador el mismo día a la misma hora.
- No se corrige un periodo de corte ya cerrado (Sprint 5 · SCRUM-43).
- No se agregan marcaciones en días posteriores a la salida del colaborador.
- Cada corrección deja el evento CORRECCION_MARCACION en la trazabilidad, con el antes y el después.
"""
import json

from app.modelos import auditoria_modelo, colaborador_modelo, correccion_modelo, salida_modelo
from app.servicios import cierre_servicio
from app.servicios.importacion_servicio import fecha_valida, hora_valida

ACCIONES = ("AGREGAR", "MODIFICAR", "ANULAR")
TIPOS = ("Entrada", "Salida")
LARGO_MAXIMO_MOTIVO = 500


class CorreccionNoValida(ValueError):
    """Los datos del formulario no permiten registrar la corrección. El mensaje se muestra al usuario."""


class FueraDeAlcance(PermissionError):
    """El colaborador no pertenece al departamento que el usuario puede consultar."""


def registrar_correccion(db, id_usuario, departamento_permitido, datos):
    """Valida y guarda una corrección. Devuelve el id_correccion.

    - `departamento_permitido`: None si el usuario ve todos los departamentos; si no, el único
      departamento que puede corregir (ver seguridad.departamento_forzado).
    - `datos`: el formulario enviado (accion, motivo, id_marcacion o id_colaborador, fecha, hora, tipo).

    Lanza CorreccionNoValida o FueraDeAlcance; en ese caso no se guarda nada.
    """
    accion = (datos.get("accion") or "").strip().upper()
    motivo = _validar_motivo(datos.get("motivo"))
    if accion not in ACCIONES:
        raise CorreccionNoValida("Elige si quieres agregar, modificar o anular la marcación.")

    correccion_modelo.iniciar_transaccion(db)
    try:
        marcacion_actual = None if accion == "AGREGAR" else _marcacion_a_corregir(db, datos.get("id_marcacion"))
        id_colaborador = marcacion_actual["id_colaborador"] if marcacion_actual else _colaborador_nuevo(datos)
        _verificar_alcance(db, id_colaborador, departamento_permitido)

        if accion == "ANULAR":
            fecha, hora, tipo = (marcacion_actual["fecha"], marcacion_actual["hora_marcacion"],
                                 marcacion_actual["tipo_marcacion"])
        else:
            fecha, hora, tipo = _validar_nueva_marcacion(datos)
            if salida_modelo.esta_fuera(db, id_colaborador, fecha):
                raise CorreccionNoValida("Ese colaborador ya no trabajaba en la empresa en esa fecha.")
            id_actual = marcacion_actual["id_registro"] if marcacion_actual else None
            if correccion_modelo.hay_otra_marcacion_a_esa_hora(db, id_colaborador, fecha, hora, id_actual):
                raise CorreccionNoValida("Ese colaborador ya tiene una marcación vigente ese día a esa hora.")

        for dia in {fecha, marcacion_actual["fecha"] if marcacion_actual else fecha}:
            if cierre_servicio.esta_cerrado(db, dia):
                raise CorreccionNoValida(cierre_servicio.MENSAJE)

        id_correccion = correccion_modelo.insertar(
            db,
            id_marcacion=marcacion_actual["id_registro"] if marcacion_actual else None,
            accion=accion, id_colaborador=id_colaborador, fecha=fecha, hora=hora, tipo=tipo,
            valor_anterior=json.dumps(dict(marcacion_actual), ensure_ascii=False) if marcacion_actual else None,
            motivo=motivo, id_usuario=id_usuario,
        )
        auditoria_modelo.registrar(db, id_usuario, "CORRECCION_MARCACION",
                                 _detalle_para_trazabilidad(id_correccion, accion, id_colaborador,
                                                            marcacion_actual, fecha, hora, tipo, motivo))
        db.commit()
        return id_correccion
    except Exception:
        db.rollback()
        raise


# ---------------------------------------------------------------------------
# Validaciones
# ---------------------------------------------------------------------------

def _validar_motivo(motivo):
    motivo = (motivo or "").strip()
    if not motivo:
        raise CorreccionNoValida("Escribe el motivo de la corrección.")
    if len(motivo) > LARGO_MAXIMO_MOTIVO:
        raise CorreccionNoValida(f"El motivo puede tener hasta {LARGO_MAXIMO_MOTIVO} caracteres.")
    return motivo


def _marcacion_a_corregir(db, id_marcacion_texto):
    try:
        id_marcacion = int(id_marcacion_texto)
    except (TypeError, ValueError):
        raise CorreccionNoValida("No se encontró la marcación que quieres corregir.") from None
    marcacion = correccion_modelo.obtener_marcacion_vigente(db, id_marcacion)
    if marcacion is None:
        raise CorreccionNoValida("Esa marcación ya no está vigente (pudo ser anulada). Actualiza la página.")
    return marcacion


def _colaborador_nuevo(datos):
    id_colaborador = (datos.get("id_colaborador") or "").strip()
    if not id_colaborador:
        raise CorreccionNoValida("Escribe el código del colaborador.")
    return id_colaborador


def _verificar_alcance(db, id_colaborador, departamento_permitido):
    colaborador = colaborador_modelo.obtener(db, id_colaborador)
    if colaborador is None:
        raise CorreccionNoValida(f"No existe un colaborador con el código {id_colaborador}.")
    if departamento_permitido is not None and colaborador["id_departamento"] != departamento_permitido:
        raise FueraDeAlcance("Ese colaborador no pertenece a tu departamento.")


def _validar_nueva_marcacion(datos):
    fecha = fecha_valida(datos.get("fecha") or "")
    hora = hora_valida(datos.get("hora") or "")
    tipo = (datos.get("tipo") or "").strip().capitalize()
    if not fecha:
        raise CorreccionNoValida("La fecha no es válida.")
    if not hora:
        raise CorreccionNoValida("La hora no es válida.")
    if tipo not in TIPOS:
        raise CorreccionNoValida("El tipo debe ser Entrada o Salida.")
    return fecha, hora, tipo


# ---------------------------------------------------------------------------
# Apoyo
# ---------------------------------------------------------------------------

def _describir(fecha, hora, tipo):
    return f"{fecha[8:10]}/{fecha[5:7]}/{fecha[:4]} {hora} {tipo}"


def _detalle_para_trazabilidad(id_correccion, accion, id_colaborador, anterior, fecha, hora, tipo, motivo):
    antes = _describir(anterior["fecha"], anterior["hora_marcacion"], anterior["tipo_marcacion"]) if anterior else "sin marcación"
    despues = "anulada" if accion == "ANULAR" else _describir(fecha, hora, tipo)
    return (f"Corrección #{id_correccion} · {accion.capitalize()} · {id_colaborador} · "
            f"Antes: {antes} · Después: {despues} · Motivo: {motivo}")
