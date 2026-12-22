# NettPlus · Sprint 5 y pedidos de la reunión con NetPlus (22/12/2026)

## Qué se hizo

| Origen | Qué hace el sistema | Dónde está |
| --- | --- | --- |
| Reunión · turnos | No habrá Excel de turnos: se crean una vez y se asignan a mano, con fechas, a una o varias personas. Un turno se suma a la jornada normal o la reemplaza | `turnos_controlador.py`, `turnos_servicio.py`, `turno_modelo.py`, `horario_modelo.py` |
| Reunión · tolerancia | Llegar de 1 a 5 minutos tarde se perdona 3 días por corte; desde el cuarto cuenta como atraso | `estadisticas_servicio.evaluar()` |
| Reunión · almuerzo | Volver tarde del almuerzo se muestra y genera alerta; no suma como atraso | `estadisticas_servicio.evaluar_dia()` |
| Reunión · atrasos en Marcaciones | Columna «Atraso» en la pantalla y en la exportación | `estadisticas_servicio.atrasos_por_marcacion()` |
| Reunión · supervisor | «Mi área»: estado de cada persona en un día y pendientes por decidir | `area_controlador.py` → `tablero()` |
| Horas extras | Se detecta el tiempo después de la salida (mínimo 30 min) y los días sin jornada; solo cuentan si se aprueban | `area_controlador.py` → `extras()`, `solicitudes_servicio.py` |
| Permisos a mano | Registrar, aprobar y rechazar solicitudes | `novedades_controlador.py`, `solicitudes_servicio.py` |
| Personal que sale (RF-02-2) | No se elimina: se registra su último día y el motivo. Hasta ese día cuenta normal; después no suma faltas ni alertas y ya no aparece en los cortes siguientes. Se conservan su historial y sus nóminas, y se puede reactivar | `personal_controlador.py` → `registrar_salida()`, `reactivar()`; `salidas_servicio.py`, `salida_modelo.py` |
| SCRUM-44 (RF-04-4) | Marcar novedades como revisadas desde la lista, la ficha y el parte diario, y filtrar por revisión | `novedades_controlador.py` → `revisar()` |
| SCRUM-43 (RF-04-2, RF-04-3) | Cierre de periodo: guarda la nómina y bloquea cargas, correcciones, turnos y solicitudes. Se reabre con motivo | `cierre_controlador.py`, `cierre_servicio.py`, `cierre_modelo.py` |
| SCRUM-45 (RNF-03, 05, 06) | Respaldo diario automático y manual. Código listo para HTTPS (`publicar.py`). **Falta el servidor** | `respaldos_controlador.py`, `respaldos_servicio.py`, `respaldo_modelo.py` |

## Reglas de la salida de personal

- No se acepta si la persona tiene marcaciones después de esa fecha o si el cambio toca un periodo cerrado.
- Después de su último día no se le asignan turnos, solicitudes ni marcaciones a mano. Si aun así marca en el reloj, sale una alerta.
- Si vuelve, se indica desde qué día: los días que estuvo fuera no cuentan como falta.
- «Personal» muestra solo a los activos; con el filtro «Estado» se ve a los demás.
- El estado laboral se deduce de las salidas registradas. La cuenta de usuario, si la tenía, se desactiva aparte en «Cuentas y roles».

## Errores corregidos

- El parte diario y los indicadores daban resultados distintos los sábados. Ahora usan el mismo cálculo.
- Las horas trabajadas contaban el almuerzo. Ahora se suman los tramos entrada–salida.
- Una alerta seguía apareciendo después de corregir la marcación.

## Tablas y columnas nuevas

`turnos`, `cierres_periodo`, `salidas_colaborador`; en `horarios`: `id_turno`, `nombre_turno`, `dias`, `regreso_almuerzo`, `adicional`, `id_usuario`;
en `novedades`: `origen`, `decidido_por`, `revisado_por`, `revisado_el`. La base se actualiza sola al arrancar y los
permisos nuevos se entregan una vez a los roles base.

## Permisos nuevos

| Permiso | RR.HH. | Jefe de área | Desarrollo org. | Administrador |
| --- | :-: | :-: | :-: | :-: |
| `ver_mi_area` | ✔ | ✔ | ✔ | ✔ |
| `gestionar_turnos`, `registrar_novedades`, `aprobar_novedades` | ✔ | ✔ (su área) | | ✔ |
| `gestionar_salidas` | ✔ | | | ✔ |
| `revisar_novedades` | ✔ | | | ✔ |
| `cerrar_periodo` | ✔ | | ✔ | ✔ |
| `administrar_respaldos` | | | | ✔ |

## Pruebas

`python -m pytest`: 102 pruebas (29 nuevas en `pruebas/test_sprint5.py`).

## Por confirmar con NetPlus

- Horas de los turnos «Sábado» (08:00–13:00) y «Noche» (18:00–23:00): son de ejemplo.
- Si la tolerancia se cuenta por corte o por semana (se cambia en Parámetros).
- Si las 15:00 es la hora de regreso del almuerzo para todos (se cambia en Parámetros).
