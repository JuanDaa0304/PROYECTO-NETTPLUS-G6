# PROYECTO-NETTPLUS-G6

Sistema web de gestión y análisis de asistencia para **NetPlus** (Grupo 6). Importa los reportes de Z-BioTime,
valida las marcaciones, calcula atrasos, faltas y horas extras, y genera reportes en Excel y PDF.

| Carpeta / archivo | Contenido |
| --- | --- |
| `Programa en funcionamiento (codigo)/nettplus/` | Código de la aplicación (Flask + SQLite). Ver su [README](Programa%20en%20funcionamiento%20(codigo)/nettplus/README.md). |
| `Programa en funcionamiento (codigo)/nettplus/SPRINT_4.md` | Qué se hizo en el Sprint 4, diseño y pruebas. |
| `Programa en funcionamiento (codigo)/nettplus/CHANGELOG.md` | Historial de cambios. |
| `Programa en funcionamiento (codigo)/LINK_GITHUB_Y_COMO_ABRIR_NETTPLUS.txt` | Pasos para abrir la página en Windows. |

## Inicio rápido (Windows)

```powershell
cd "Programa en funcionamiento (codigo)\nettplus"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

Abrir http://127.0.0.1:5000. Para cargar usuarios y datos de prueba en una base vacía: `python cargar_demo.py`.

## Estado

| Sprint | Contenido |
| --- | --- |
| Sprint 2 | Importación de marcaciones, colaboradores, historial, parte diario, sesión y permisos por rol. |
| Sprint 3 | Exportar a Excel, horarios y turnos, permisos y horas extras, inconsistencias. |
| Sprint 4 | Reportes en PDF (SCRUM-40), importación del archivo real de NetPlus en Excel o CSV (SCRUM-41) y corrección de marcaciones (SCRUM-42). |
