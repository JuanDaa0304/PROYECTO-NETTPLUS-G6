# PROYECTO-NETTPLUS-G6

Sistema web de gestión y análisis de asistencia para **NetPlus** (Grupo 6). Importa los reportes de Z-BioTime
(Excel o CSV), valida las marcaciones, calcula atrasos, faltas y horas extras, permite corregir marcaciones y genera
reportes en Excel y PDF. Arquitectura **MVC** con Flask.

| Carpeta / archivo | Contenido |
| --- | --- |
| [`Programa en funcionamiento (codigo)/nettplus/`](Programa%20en%20funcionamiento%20(codigo)/nettplus/README.md) | Código de la aplicación y su README (estructura de carpetas explicada). |
| [`…/nettplus/docs/SPRINT_4.md`](Programa%20en%20funcionamiento%20(codigo)/nettplus/docs/SPRINT_4.md) | Qué se hizo en el Sprint 4, diseño y pruebas. |
| [`…/nettplus/docs/MAPA_DE_PANTALLAS.md`](Programa%20en%20funcionamiento%20(codigo)/nettplus/docs/MAPA_DE_PANTALLAS.md) | Qué código hay detrás de cada pantalla y botón. |
| [`…/nettplus/docs/CHANGELOG.md`](Programa%20en%20funcionamiento%20(codigo)/nettplus/docs/CHANGELOG.md) | Historial de cambios. |
| `Programa en funcionamiento (codigo)/LINK_GITHUB_Y_COMO_ABRIR_NETTPLUS.txt` | Pasos para abrir la página en Windows. |

## Inicio rápido (Windows)

```powershell
cd "Programa en funcionamiento (codigo)\nettplus"
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python cargar_demo.py      # solo la primera vez: usuarios y datos de prueba
python run.py
```

Abrir http://127.0.0.1:5000 y entrar con `admin` / `admin123`. Pruebas: `python -m pytest` (73 pruebas).

## Estado

| Sprint | Contenido |
| --- | --- |
| Sprint 2 | Importación de marcaciones, colaboradores, historial, parte diario, sesión y permisos por rol. |
| Sprint 3 | Exportar a Excel, horarios y turnos, permisos y horas extras, inconsistencias. |
| Sprint 4 | Reportes en PDF (SCRUM-40), importación del archivo real de NetPlus en Excel o CSV (SCRUM-41) y corrección de marcaciones (SCRUM-42). Código reorganizado en MVC. |

Las versiones anteriores del código quedan en el historial de Git (pestaña *Commits*).
