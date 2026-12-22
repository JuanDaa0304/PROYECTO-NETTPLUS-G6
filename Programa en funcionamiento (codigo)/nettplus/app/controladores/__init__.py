"""CONTROLADORES: reciben el clic del usuario y deciden qué hacer.

Cómo encontrar el código de un botón: en el HTML dice, por ejemplo, url_for('personal.ficha')
    personal -> archivo controladores/personal_controlador.py
    ficha    -> función def ficha() dentro de ese archivo
"""
from app.controladores import (
    alertas_controlador,
    area_controlador,
    auditoria_controlador,
    auth_controlador,
    ayuda_controlador,
    buscar_controlador,
    cierre_controlador,
    cuentas_controlador,
    importacion_controlador,
    indicadores_controlador,
    informes_controlador,
    marcaciones_controlador,
    nomina_controlador,
    novedades_controlador,
    panel_controlador,
    parametros_controlador,
    perfil_controlador,
    personal_controlador,
    respaldos_controlador,
    turnos_controlador,
)

CONTROLADORES = [
    auth_controlador,
    panel_controlador,
    importacion_controlador,
    personal_controlador,
    marcaciones_controlador,
    novedades_controlador,
    informes_controlador,
    indicadores_controlador,
    nomina_controlador,
    alertas_controlador,
    cuentas_controlador,
    parametros_controlador,
    auditoria_controlador,
    perfil_controlador,
    ayuda_controlador,
    buscar_controlador,
    area_controlador,
    turnos_controlador,
    cierre_controlador,
    respaldos_controlador,
]
