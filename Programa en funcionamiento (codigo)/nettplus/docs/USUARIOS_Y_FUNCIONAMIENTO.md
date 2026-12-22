# NettPlus: usuarios y funcionamiento

## 1. Cómo funciona el sistema

1. **Se cargan las marcaciones.** RR.HH. sube el Excel de Z-BioTime, revisa la vista previa y confirma. El sistema avisa si hay filas repetidas o incompletas.
2. **Se asignan los turnos.** Quien no tiene turno sigue el horario general (08:00 a 19:00). Los turnos de sábado o de noche se asignan a mano, con fechas.
3. **El sistema calcula solo** los atrasos, las faltas, las horas trabajadas y las posibles horas extras de cada persona.
4. **Se resuelven los pendientes.** Se corrigen las marcas olvidadas y se aprueban permisos y horas extras.
5. **Se cierra el corte (del 21 al 20).** La nómina queda guardada y ya no se puede cambiar, salvo que se reabra con un motivo.

### Reglas que aplica

| Tema | Regla |
|---|---|
| Atraso | Llegar más de 5 minutos tarde |
| Tolerancia | De 1 a 5 minutos se perdona 3 días por corte; desde el cuarto día es atraso |
| Almuerzo | Volver más de 5 minutos después de las 15:00 se muestra y genera alerta, pero no suma como atraso |
| Falta | No marcar en un día de trabajo, sin permiso aprobado. Los feriados no cuentan |
| Persona que sale | No se elimina. Cuenta normal hasta su último día y después no suma faltas; su historial se conserva |
| Horas trabajadas | No incluyen el almuerzo |
| Horas extras | Se proponen desde 30 minutos después de la salida, o si marcó un día sin jornada. Solo cuentan si se aprueban |
| Alertas | Avisan de faltas, atrasos, marcas incompletas, regresos tarde, turnos sin asistir y solicitudes sin respuesta |

Estos valores se cambian en **Parámetros y feriados**.

## 2. Qué ve cada usuario

| Apartado | RR.HH. | Jefe de área | Contabilidad | Desarrollo org. | Administrador |
|---|:-:|:-:|:-:|:-:|:-:|
| Inicio | ✔ | ✔ | ✔ | ✔ | ✔ |
| Mi área | ✔ | ✔ | | ✔ | ✔ |
| Carga de archivos | ✔ | | | | ✔ |
| Registro de cargas | ✔ | | | ✔ | ✔ |
| Alertas | ✔ | ✔ | | ✔ | ✔ |
| Personal | ✔ | ✔ | | ✔ | ✔ |
| Marcaciones | ✔ | ✔ | | ✔ | ✔ |
| Permisos y horas extras | ✔ | ✔ | ✔ | ✔ | ✔ |
| Horarios y turnos | ✔ | ✔ | | ✔ | ✔ |
| Horas extras | ✔ | ✔ | | | ✔ |
| Parte diario | ✔ | ✔ | | | ✔ |
| Indicadores | ✔ | ✔ | | ✔ | ✔ |
| Resumen de nómina | | | ✔ | ✔ | ✔ |
| Cierre de periodo | ✔ | | ✔ (solo ver) | ✔ | ✔ |
| Cuentas y roles | | | | ✔ (solo usuarios) | ✔ |
| Parámetros y feriados | | | | | ✔ |
| Trazabilidad | ✔ | | | ✔ | ✔ |
| Respaldos | | | | | ✔ |

El **jefe de área solo ve a las personas de su departamento**. Los demás ven toda la empresa.

Todos tienen también **Ayuda** y **Mi perfil** (cambiar contraseña), y pueden exportar a Excel. El PDF está en Marcaciones, Permisos y horas extras, Parte diario, Personal y Nómina.

## 3. Qué hace cada usuario

### Asistente de RR.HH. (`admin`)
Lleva el trabajo diario.
- Carga los archivos de Z-BioTime.
- Agrega, modifica o anula marcaciones, siempre con un motivo.
- Crea turnos y los asigna a cualquier persona.
- Registra y aprueba permisos, vacaciones y horas extras.
- Marca las novedades como revisadas y escribe notas en la ficha de cada persona.
- Registra la salida de quien deja la empresa, desde su ficha, y lo reactiva si vuelve.
- Cierra y reabre el corte.

### Jefe de área o supervisor (`jefe`)
Controla a su equipo.
- Ve en **Mi área** cómo está cada persona: a tiempo, atrasada, sin marcar o con permiso.
- Asigna turnos a su gente.
- Registra y aprueba permisos y horas extras de su área.
- Consulta marcaciones, atrasos, alertas e indicadores de su área.

### Contabilidad (`contabilidad`)
Consulta lo necesario para pagar.
- Ve el **Resumen de nómina**: días, faltas, atrasos, horas trabajadas y horas extras aprobadas.
- Exporta la nómina a Excel o PDF.
- Consulta permisos y si el corte ya está cerrado.

### Desarrollo organizacional (`desarrollo`)
Analiza y supervisa.
- Ve los indicadores por área y por persona, y la nómina.
- Crea y desactiva cuentas de usuario.
- Cierra y reabre el corte.
- Revisa en Trazabilidad quién hizo cada cambio.

### Administrador del sistema (`administrador`)
Configura el sistema y tiene acceso a todo.
- Administra usuarios, roles y permisos.
- Cambia horas, tolerancia, límites de alertas y feriados.
- Crea y descarga respaldos. Además se guarda uno automático cada día de uso.

Los permisos de cada rol se pueden cambiar en **Cuentas y roles**.

## 4. Por confirmar con NetPlus

- Horas de los turnos «Sábado» (08:00 a 13:00) y «Noche» (18:00 a 23:00). Son de ejemplo.
- Si la tolerancia se cuenta por corte o por semana.
- Si las 15:00 es la hora de regreso del almuerzo para todos.
