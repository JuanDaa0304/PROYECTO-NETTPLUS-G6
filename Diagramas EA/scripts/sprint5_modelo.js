var DIR = "C:\\Users\\A S U S\\Documents\\QUINTO CICLO\\PROYECTO NETTPLUS\\Diagramas EA\\";
var ROOT = null, LOG = [];
function log(m){ LOG.push(m); }
/* ---------- utilidades ---------- */
function findPkg(p, name){
  if (p.Name == name) return p;
  for (var i = 0; i < p.Packages.Count; i++){ var r = findPkg(p.Packages.GetAt(i), name); if (r) return r; }
  return null;
}
function findEl(p, name, type){
  for (var i = 0; i < p.Elements.Count; i++){ var e = p.Elements.GetAt(i); if (e.Name == name && (!type || e.Type == type)) return e; }
  for (var k = 0; k < p.Packages.Count; k++){ var r = findEl(p.Packages.GetAt(k), name, type); if (r) return r; }
  return null;
}
function delEl(p, name, type){
  for (var i = p.Elements.Count - 1; i >= 0; i--){
    var e = p.Elements.GetAt(i);
    if (e.Name == name && (!type || e.Type == type)){ p.Elements.DeleteAt(i, true); p.Elements.Refresh(); log("eliminado " + name); return true; }
  }
  return false;
}
function delConn(e, typ, supplierName){
  for (var i = e.Connectors.Count - 1; i >= 0; i--){
    var c = e.Connectors.GetAt(i);
    if (c.Type == typ && c.ClientID == e.ElementID && Repository.GetElementByID(c.SupplierID).Name == supplierName){
      e.Connectors.DeleteAt(i, true); e.Connectors.Refresh(); log("conector " + typ + " " + e.Name + "->" + supplierName + " eliminado"); return true;
    }
  }
  return false;
}
function attr(e, name, type, classifierId){
  for (var i = 0; i < e.Attributes.Count; i++){
    var a0 = e.Attributes.GetAt(i);
    if (a0.Name == name){ a0.Type = type; if (classifierId) a0.ClassifierID = classifierId; a0.Update(); return a0; }
  }
  var a = e.Attributes.AddNew(name, type); a.Visibility = "Private";
  if (classifierId) a.ClassifierID = classifierId;
  a.Update(); e.Attributes.Refresh(); return a;
}
function op(e, name, params, ret){
  var m = null, i;
  for (i = 0; i < e.Methods.Count; i++){ if (e.Methods.GetAt(i).Name == name){ m = e.Methods.GetAt(i); break; } }
  if (!m){ m = e.Methods.AddNew(name, ret); m.Visibility = "Public"; m.Update(); e.Methods.Refresh(); }
  m.ReturnType = ret; m.Update();
  for (i = m.Parameters.Count - 1; i >= 0; i--) m.Parameters.DeleteAt(i, true);
  m.Parameters.Refresh();
  for (i = 0; i < params.length; i++){ var p = m.Parameters.AddNew(params[i][0], params[i][1]); p.Position = i; p.Kind = "in"; p.Update(); }
  m.Parameters.Refresh(); m.Update(); e.Methods.Refresh();
  return m;
}
function setNotes(e, txt){ e.Notes = txt; e.Update(); }
function place(d, e, l, t, w, h, seq){
  var o = d.DiagramObjects.AddNew("l=" + l + ";r=" + (l + w) + ";t=" + t + ";b=" + (t + h) + ";", "");
  o.ElementID = e.ElementID;
  if (seq != null) o.Sequence = seq;
  o.Update(); d.DiagramObjects.Refresh(); return o;
}
function newEl(pkg, name, type, stereo, notes, subtype){
  var e = pkg.Elements.AddNew(name, type);
  if (stereo) e.Stereotype = stereo;
  if (notes) e.Notes = notes;
  if (subtype != null) e.Subtype = subtype;
  e.Update(); pkg.Elements.Refresh(); return e;
}
function note(pkg, d, txt, l, t, w, h){ var n = newEl(pkg, "Nota", "Note", "", txt.replace(/\r?\n/g, "\r\n")); place(d, n, l, t, w, h); return n; }
function diag(pkg, name){ for (var i = 0; i < pkg.Diagrams.Count; i++){ if (pkg.Diagrams.GetAt(i).Name == name) return pkg.Diagrams.GetAt(i); } return null; }
function delPkg(name){
  for (var i = ROOT.Packages.Count - 1; i >= 0; i--){ if (ROOT.Packages.GetAt(i).Name == name) ROOT.Packages.DeleteAt(i, false); }
  ROOT.Packages.Refresh();
}
function newPkg(name){ var p = ROOT.Packages.AddNew(name, "Package"); p.Update(); ROOT.Packages.Refresh(); return p; }

/* NettPlus - Sprints 3 a 5 (22/12/2026): clases, casos de uso, secuencia y actividades que faltaban.
   No borra nada de lo anterior. Lo nuevo va en sus propios paquetes: si se vuelve a ejecutar, se rehacen solo esos. */
var OUT = DIR + "revision\\v6\\";
function arr(x){ return x instanceof Array ? x : [x]; }
function assoc(cli, sup, name, rc, cc, rs, cs){ cli.Connectors.Refresh();
  for (var i = 0; i < cli.Connectors.Count; i++){ var c0 = cli.Connectors.GetAt(i); if (c0.Name == name && c0.Type == "Association" && c0.ClientID == cli.ElementID && c0.SupplierID == sup.ElementID) return; }
  var a = cli.Connectors.AddNew(name, "Association"); a.SupplierID = sup.ElementID; a.Update();
  a.ClientEnd.Role = rc; a.ClientEnd.Cardinality = cc; a.ClientEnd.Update();
  a.SupplierEnd.Role = rs; a.SupplierEnd.Cardinality = cs; a.SupplierEnd.Update(); a.Update(); cli.Connectors.Refresh();
}
function dep(cli, sup, st, guard){ cli.Connectors.Refresh();
  for (var i = 0; i < cli.Connectors.Count; i++){ var c0 = cli.Connectors.GetAt(i); if (c0.Stereotype == st && c0.ClientID == cli.ElementID && c0.SupplierID == sup.ElementID) return; }
  var c = cli.Connectors.AddNew(guard ? "[" + guard + "]" : "", "Dependency"); c.Stereotype = st; c.SupplierID = sup.ElementID; c.Update(); cli.Connectors.Refresh();
}
function line(cli, sup, tipo){ cli.Connectors.Refresh();
  for (var i = 0; i < cli.Connectors.Count; i++){ var c0 = cli.Connectors.GetAt(i); if (c0.Type == tipo && c0.ClientID == cli.ElementID && c0.SupplierID == sup.ElementID) return; }
  var c = cli.Connectors.AddNew("", tipo); c.SupplierID = sup.ElementID; c.Update(); cli.Connectors.Refresh();
}
function sub(p, name, rehacer){ PASO_ACT = "paquete " + name;
  for (var i = p.Packages.Count - 1; i >= 0; i--){ if (p.Packages.GetAt(i).Name == name){ if (!rehacer) return p.Packages.GetAt(i); p.Packages.DeleteAt(i, false); } }
  p.Packages.Refresh(); var q = p.Packages.AddNew(name, "Package"); q.Update(); p.Packages.Refresh(); return q;
}
function clase(p, name, notas, attrs, ops){
  var e = findEl(p, name, "Class"), i;
  if (!e){ e = newEl(p, name, "Class", "", notas); }
  if (notas) setNotes(e, notas);
  for (i = 0; i < attrs.length; i++) attr(e, attrs[i][0], attrs[i][1]);
  for (i = 0; i < ops.length; i++) op(e, ops[i][0], ops[i][1], ops[i][2]);
  return e;
}
function nuevoDiag(p, name, tipo){
  for (var i = p.Diagrams.Count - 1; i >= 0; i--){ if (p.Diagrams.GetAt(i).Name == name){
    var v = p.Diagrams.GetAt(i), ids = "|";
    for (var k = 0; k < v.DiagramObjects.Count; k++) ids += v.DiagramObjects.GetAt(k).ElementID + "|";
    for (k = p.Elements.Count - 1; k >= 0; k--){ var n = p.Elements.GetAt(k); if (n.Type == "Note" && ids.indexOf("|" + n.ElementID + "|") >= 0) p.Elements.DeleteAt(k, false); }
    p.Elements.Refresh(); p.Diagrams.DeleteAt(i, false); } }
  p.Diagrams.Refresh(); var d = p.Diagrams.AddNew(name, tipo); d.Update(); p.Diagrams.Refresh(); return d;
}

/* ---------- 05 Clases ---------- */
function clases5(){
  var p = findPkg(ROOT, "05 Diagrama de clases");
  var S = "String", I = "Integer", D = "Date", T = "Time", B = "Boolean", DT = "DateTime";
  var K = {};
  K.col = clase(p, "Colaborador", "", [], []);
  K.usu = clase(p, "Usuario", "", [["debeCambiarClave", B], ["ultimoAcceso", DT]],
    [["crear", [["nombreUsuario", S], ["nombre", S], ["idRol", I], ["idDepartamento", I]], "void"]]);
  K.rol = clase(p, "Rol", "", [["color", S], ["esSistema", B]], [["guardarPermisos", [["codigos", "String[*]"]], "void"]]);
  K.perm = clase(p, "Permiso", "Código: tablas permisos (clave: codigo) y rol_permiso (relación Rol-Permiso) · modelos/usuario_modelo.py. Sprint 3.", [["codigo", S], ["nombre", S], ["descripcion", S]], []);
  K.corr = clase(p, "Correccion", "Código: tabla correcciones_marcacion (solo inserción) y vista marcaciones_vigentes · modelos/correccion_modelo.py · servicios/correccion_servicio.py. Sprint 4.",
    [["idMarcacion", I], ["accionCorreccion", S]], [["registrar", [["accion", S], ["motivo", S], ["marcacion", "RegistroAsistencia"]], I]]);
  K.hor = clase(p, "Horario", "Código: tabla horarios · modelos/horario_modelo.py · servicios/horarios_servicio.py (Excel) y turnos_servicio.py (a mano). Un turno adicional se suma a la jornada; el resto la reemplaza. Sprint 3 y 5.",
    [["nombreTurno", S], ["dias", S], ["regresoAlmuerzo", T], ["adicional", B]],
    [["chocaConTurno", [["idColaborador", S], ["turno", "Turno"], ["desde", D], ["hasta", D]], B], ["asignarTurno", [["idColaborador", S], ["turno", "Turno"], ["desde", D], ["hasta", D]], "void"],
     ["insertarLote", [["horarios", "Horario[*]"]], "void"], ["cambiarFin", [["hasta", D]], "void"]]);
  K.nov = clase(p, "Novedad", "Código: tabla novedades · modelos/novedad_modelo.py · servicios/novedades_servicio.py (Excel) y solicitudes_servicio.py (a mano). origen: IMPORTADA, MANUAL o DETECTADA (hora extra). Sprint 3 y 5.",
    [["horaInicio", T], ["horaFin", T], ["origen", S], ["revisadoEl", DT]],
    [["listar", [["filtro", "FiltroConsulta"]], "Novedad[*]"], ["registrar", [["idColaborador", S], ["tipo", S], ["desde", D], ["hasta", D], ["motivo", S], ["estado", S]], "void"],
     ["seCruza", [["idColaborador", S], ["tipo", S], ["desde", D], ["hasta", D]], B], ["decidir", [["estado", S]], "void"]]);
  K.ind = clase(p, "IndicadoresAsistencia", "Código: servicios/estadisticas_servicio.py (evaluar); no se guarda en la base. Sprint 3 y 5.", [["regresosTarde", I], ["horasTrabajadas", "Decimal"], ["horasExtrasPorDecidir", "Decimal"]],
    [["evaluar", [["desde", D], ["hasta", D], ["idDepartamento", I]], "IndicadoresAsistencia"], ["extrasDetectadas", [["desde", D], ["hasta", D]], "Novedad[*]"]]);
  K.tur = clase(p, "Turno", "Código: tabla turnos · modelos/turno_modelo.py · servicios/turnos_servicio.py. Al asignarlo se copian sus horas en Horario. Reunión con NetPlus, Sprint 5.",
    [["idTurno", I], ["nombre", S], ["dias", S], ["horaInicio", T], ["horaFin", T], ["regresoAlmuerzo", T], ["adicional", B], ["activo", B]],
    [["obtener", [["idTurno", I]], "Turno"], ["guardar", [], "void"], ["cambiarEstado", [], "void"]]);
  K.cie = clase(p, "CierrePeriodo", "Código: tabla cierres_periodo · modelos/cierre_modelo.py · servicios/cierre_servicio.py. resumen = nómina guardada al cerrar. SCRUM-43, Sprint 5.",
    [["idCierre", I], ["estado", S], ["fechaHora", DT], ["observacion", S], ["resumen", S], ["reabiertoEl", DT], ["motivoReapertura", S]],
    [["hayCerrado", [["desde", D], ["hasta", D]], B], ["cerrar", [["observacion", S], ["resumen", S]], "void"], ["reabrir", [["motivo", S]], "void"]]);
  K.sal = clase(p, "SalidaColaborador", "Código: tabla salidas_colaborador · modelos/salida_modelo.py · servicios/salidas_servicio.py. No se borra al colaborador: cuenta hasta su último día. RF-02-2, Sprint 5.",
    [["idSalida", I], ["fechaSalida", D], ["motivo", S], ["registradoEl", DT], ["fechaRegreso", D], ["reactivadoEl", DT]],
    [["registrar", [["idColaborador", S], ["fechaSalida", D], ["motivo", S]], "void"], ["reactivar", [["fechaRegreso", D]], "void"], ["estaFuera", [["idColaborador", S], ["fecha", D]], B]]);
  K.par = clase(p, "Parametro", "Código: tabla parametros · modelos/parametro_modelo.py. Reglas configurables: hora de entrada, tolerancia, corte y límites de alertas. Sprint 3.",
    [["clave", S], ["valor", S], ["nombre", S], ["descripcion", S], ["tipo", S], ["grupo", S]], [["valores", [], "Parametro[*]"], ["guardar", [["clave", S], ["valor", S]], "void"]]);
  K.fer = clase(p, "Feriado", "Código: tabla feriados · modelos/feriado_modelo.py. Sprint 3.", [["fecha", D], ["descripcion", S]], [["delRango", [["desde", D], ["hasta", D]], "Feriado[*]"], ["guardar", [], "void"]]);
  K.nota = clase(p, "NotaColaborador", "Código: tabla notas_colaborador · modelos/nota_modelo.py. Sprint 3.", [["idNota", I], ["fechaHora", DT], ["texto", S]], [["agregar", [["texto", S]], "void"], ["eliminar", [], "void"]]);
  K.ale = clase(p, "AlertaVista", "Código: tabla alertas_vistas · modelos/alerta_modelo.py · servicios/alertas_servicio.py. Guarda qué alertas ya vio cada usuario. Sprint 3.", [["clave", S], ["fechaHora", DT]], [["marcarVistas", [["claves", "String[*]"]], "void"]]);
  var C = function(n){ return findEl(p, n, "Class"); };
  K.per = C("PeriodoNomina"); K.dep = C("Departamento"); K.reg = C("RegistroAsistencia"); K.ev = C("EventoAuditoria"); K.imp = C("Importacion"); K.inc = C("IncidenciaImportacion"); K.con = C("ConsolidadoMensual"); K.ses = C("Sesion");
  assoc(K.hor, K.tur, "se crea desde", "asignaciones", "0..*", "turnoOrigen", "0..1");
  assoc(K.nov, K.usu, "es decidida por", "novedadesDecididas", "0..*", "responsable", "0..1");
  assoc(K.cie, K.per, "cierra", "cierres", "0..*", "periodo", "1");
  assoc(K.cie, K.usu, "es cerrado por", "cierresRealizados", "0..*", "responsable", "1");
  assoc(K.sal, K.col, "corresponde a", "salidas", "0..*", "colaborador", "1");
  assoc(K.sal, K.usu, "es registrada por", "salidasRegistradas", "0..*", "responsable", "1");
  assoc(K.nota, K.col, "describe a", "notas", "0..*", "colaborador", "1");
  assoc(K.nota, K.usu, "es escrita por", "notasEscritas", "0..*", "autor", "1");
  assoc(K.ale, K.usu, "es vista por", "alertasVistas", "0..*", "usuario", "1");
  p.Elements.Refresh();

  var d1 = nuevoDiag(p, "Clases - Turnos, novedades y cierre (Sprint 5)", "Logical");
  place(d1, K.tur, 40, 40, 300, 215); place(d1, K.hor, 480, 40, 420, 260); place(d1, K.col, 1080, 40, 440, 170);
  place(d1, K.dep, 1700, 40, 260, 80); place(d1, K.sal, 1080, 420, 440, 190); place(d1, K.nov, 480, 480, 440, 270);
  place(d1, K.usu, 1080, 800, 440, 190); place(d1, K.cie, 480, 960, 400, 200); place(d1, K.per, 40, 1000, 280, 90);
  note(p, d1, "Reglas\n· El turno se asigna a mano y se copia en Horario: editarlo no cambia lo ya asignado.\n· Un periodo cerrado no admite cargas, turnos, solicitudes, correcciones ni salidas que lo cambien.\n· El colaborador que sale no se elimina: SalidaColaborador guarda su último día y su regreso.\n· Horas de los turnos por confirmar con NetPlus.", 1700, 420, 330, 190);
  var d2 = nuevoDiag(p, "Clases - Seguridad, parámetros y alertas (Sprints 3 a 5)", "Logical");
  place(d2, K.perm, 40, 40, 280, 130); place(d2, K.rol, 480, 40, 340, 150); place(d2, K.usu, 1000, 40, 460, 190); place(d2, K.ses, 1660, 40, 280, 120);
  place(d2, K.ale, 1660, 340, 320, 90); place(d2, K.nota, 1000, 400, 300, 120); place(d2, K.col, 1000, 680, 440, 170); place(d2, K.ev, 480, 340, 320, 120);
  place(d2, K.corr, 480, 620, 420, 160); place(d2, K.reg, 480, 940, 440, 180); place(d2, K.par, 40, 340, 300, 160); place(d2, K.fer, 40, 620, 300, 90);
  note(p, d2, "La tabla rol_permiso es la relación muchos a muchos entre Rol y Permiso.\nCorreccion nunca modifica RegistroAsistencia: la vista marcaciones_vigentes muestra la última versión.\nParametro y Feriado son configuración que lee IndicadoresAsistencia.", 40, 900, 330, 130);
  var dg = diag(p, "Diagrama de clases - NettPlus");
  for (var z = 0; z < dg.DiagramObjects.Count; z++){ var en = Repository.GetElementByID(dg.DiagramObjects.GetAt(z).ElementID);
    if (en.Type == "Note") setNotes(en, "Trazabilidad con el código (Sprint 5, Flask + SQLite, MVC): las clases con datos corresponden a una tabla y cada una indica en sus notas su tabla y su módulo.\r\nIndicadoresAsistencia, FiltroConsulta, PeriodoNomina y los reportes se calculan y no se guardan; el cierre guarda la nómina en CierrePeriodo.\r\nTurno, CierrePeriodo, SalidaColaborador, Parametro, Feriado, NotaColaborador y AlertaVista están en los otros dos diagramas de clases."); }
  log("clases ok"); return K;
}

/* ---------- 04 Casos de uso ---------- */
function casos5(){
  var pAct = findPkg(ROOT, "02 Actores"), base = findPkg(ROOT, "04 Casos de uso específicos"), SIS = "Sistema de gestión y análisis de asistencia NetPlus";
  var act = function(n){ return findEl(pAct, n, "Actor"); };
  var A = act("Asistente de RR.HH."), J = act("Jefe de área"), DO = act("Desarrollo organizacional"), U = act("Usuario autenticado"), AD = act("Administrador del sistema");
  if (!AD) AD = newEl(pAct, "Administrador del sistema", "Actor", "", "Administra roles, permisos, parámetros y feriados. En el código es el rol de sistema: tiene todos los permisos.");
  line(AD, U, "Generalization");
  var R = function(cod){ var enc = null; (function rec(p){ for (var i = 0; i < p.Elements.Count && !enc; i++){ var e = p.Elements.GetAt(i); if (e.Type == "Requirement" && e.Name.indexOf(cod + " ") == 0) enc = e; } for (var k = 0; k < p.Packages.Count && !enc; k++) rec(p.Packages.GetAt(k)); })(findPkg(ROOT, "Requisitos funcionales")); return enc; };
  var uc = function(p, n, notas, rfs){ PASO_ACT = "caso " + n; var e = newEl(p, n, "UseCase", "", notas); for (var i = 0; i < rfs.length; i++){ var r = R(rfs[i]); if (r) dep(e, r, "trace"); else log("sin req " + rfs[i]); } return e; };

  var p8 = sub(base, "08 Turnos, solicitudes y horas extras", true);
  var c14 = uc(p8, "CU-14 Asignar turnos", "Fuente: RF-01-10 y reunión con NetPlus (los turnos se asignan a mano).", ["RF-01-10"]);
  var c15 = uc(p8, "CU-15 Registrar solicitud a mano", "Permisos, ausencias, vacaciones u horas extras sin Excel. Fuente: RF-01-9 y reunión con NetPlus.", ["RF-01-9"]);
  var c16 = uc(p8, "CU-16 Aprobar horas extras", "Fuente: RF-03-4 y reunión con NetPlus.", ["RF-03-4"]);
  var c17 = uc(p8, "CU-17 Supervisar mi área", "Tablero del jefe: estado de cada persona en un día y pendientes. Fuente: RF-04-1, RF-02-3 y reunión con NetPlus.", ["RF-04-1", "RF-02-3"]);
  var x1 = uc(p8, "Crear o editar turno", "Extiende CU-14 si el turno no existe en el catálogo.", ["RF-01-10"]);
  var x2 = uc(p8, "Verificar periodo abierto", "No se cambia un corte cerrado. RF-04-2", ["RF-04-2"]);
  var x3 = uc(p8, "Aprobar o rechazar solicitud", "Extiende CU-15 si el usuario puede aprobar. RF-01-9", ["RF-01-9"]);
  var x4 = uc(p8, "Detectar horas extras", "Tiempo trabajado después de la salida o en un día sin jornada. RF-03-4", ["RF-03-4"]);
  PASO_ACT = "relaciones 08"; dep(x1, c14, "extend", "el turno no existe"); dep(c14, x2, "include"); dep(c15, x2, "include"); dep(c16, x2, "include"); dep(x3, c15, "extend", "tiene permiso para aprobar"); dep(c16, x4, "include");
  var i, l8 = [c14, c15, c16, c17]; for (i = 0; i < 4; i++){ line(A, l8[i], "Association"); line(J, l8[i], "Association"); } line(DO, c17, "Association");
  PASO_ACT = "diagrama 08"; var b8 = newEl(p8, SIS, "Boundary"), d8 = nuevoDiag(p8, "08 Turnos, solicitudes y horas extras", "Use Case");
  place(d8, b8, 280, 0, 720, 640, 50);
  place(d8, c14, 330, 80, 260, 70, 1); place(d8, c15, 330, 230, 260, 70, 1); place(d8, c16, 330, 380, 260, 70, 1); place(d8, c17, 330, 530, 260, 70, 1);
  place(d8, x1, 690, 50, 260, 70, 1); place(d8, x2, 690, 190, 260, 70, 1); place(d8, x3, 690, 320, 260, 70, 1); place(d8, x4, 690, 450, 260, 70, 1);
  place(d8, A, 60, 130, 50, 90, 1); place(d8, J, 60, 340, 50, 90, 1); place(d8, DO, 60, 540, 50, 90, 1);

  var p9 = sub(base, "09 Cierre de periodo y salida de personal", true);
  var c18 = uc(p9, "CU-18 Cerrar periodo de corte", "Guarda la nómina y bloquea los cambios. Fuente: RF-04-2, RF-04-3 (SCRUM-43).", ["RF-04-2", "RF-04-3"]);
  var c19 = uc(p9, "CU-19 Registrar salida de colaborador", "Se registra el último día; no se elimina a la persona. Fuente: RF-02-2.", ["RF-02-2"]);
  var y1 = uc(p9, "Revisar pendientes del corte", "Días sin cargar, solicitudes, marcaciones incompletas, horas extras y novedades sin revisar. RF-04-3", ["RF-04-3"]);
  var y2 = uc(p9, "Reabrir periodo", "Extiende CU-18 si hay que corregir un corte cerrado; exige motivo. RF-04-2", ["RF-04-2"]);
  var y3 = uc(p9, "Reactivar colaborador", "Extiende CU-19 si la persona vuelve. RF-02-2", ["RF-02-2"]);
  var aud = findEl(base, "Registrar evento de auditoría", "UseCase");
  PASO_ACT = "relaciones 09"; dep(c18, y1, "include"); dep(y2, c18, "extend", "hay que corregir un corte cerrado"); dep(c18, aud, "include"); dep(c19, aud, "include"); dep(c19, x2, "include"); dep(y3, c19, "extend", "la persona vuelve");
  line(A, c18, "Association"); line(DO, c18, "Association"); line(A, c19, "Association");
  PASO_ACT = "diagrama 09"; var b9 = newEl(p9, SIS, "Boundary"), d9 = nuevoDiag(p9, "09 Cierre de periodo y salida de personal", "Use Case");
  place(d9, b9, 280, 0, 720, 720, 50);
  place(d9, c18, 330, 170, 260, 70, 1); place(d9, c19, 330, 490, 260, 70, 1);
  place(d9, y1, 690, 50, 260, 70, 1); place(d9, y2, 690, 170, 260, 70, 1); place(d9, aud, 690, 330, 260, 70, 1); place(d9, x2, 690, 480, 260, 70, 1); place(d9, y3, 690, 610, 260, 70, 1);
  place(d9, DO, 60, 120, 50, 90, 1); place(d9, A, 60, 350, 50, 90, 1);

  PASO_ACT = "diagrama 07"; var d7 = diag(findPkg(base, "07 Acceso y trazabilidad"), "07 Acceso y trazabilidad"), c13 = findEl(base, "CU-13 Administrar usuarios y roles", "UseCase"), ya = false;
  line(AD, c13, "Association");
  for (i = 0; i < d7.DiagramObjects.Count; i++){ var od = d7.DiagramObjects.GetAt(i); if (od.ElementID == AD.ElementID){ ya = true; od.left = 230; od.right = 280; od.top = -740; od.bottom = -830; od.Update(); } }
  if (!ya) place(d7, AD, 230, 740, 50, 90, 1);
  log("casos ok");
  return {A: A, J: J, DO: DO, U: U, AD: AD};
}

/* ---------- 06 Secuencia: Y(n) es la altura del mensaje n ---------- */
var PASO = 215;
function Y(n){ return 99 + 35 * n; }
function sec(p, titulo, actor, vidas, msgs, frags, nota){
  var L = [], F = [], cx = {A: 105}, i, d = p.Diagrams.AddNew(titulo, "Sequence"); d.Update(); p.Diagrams.Refresh();
  var ob = {A: actor}; place(d, actor, 75, 40, 60, 90);
  for (i = 0; i < vidas.length; i++){
    var v = vidas[i], esClase = typeof v[1] != "string";
    var e = newEl(p, esClase ? "" : v[1], "Object", esClase ? "entity" : v[2], v[3] || "");
    if (esClase){ e.ClassifierID = v[1].ElementID; e.Update(); }
    ob[v[0]] = e; cx[v[0]] = 300 + PASO * i; place(d, e, cx[v[0]] - 80, 40, 160, 60);
  }
  for (i = 0; i < msgs.length; i++){
    var m = msgs[i], c = ob[m[0]].Connectors.AddNew(m[2], "Sequence");
    c.SupplierID = ob[m[1]].ElementID; c.SequenceNo = i + 1; c.DiagramID = d.DiagramID; c.Update();
    if (m[3]) Repository.Execute("UPDATE t_connector SET PDATA4='1' WHERE Connector_ID=" + c.ConnectorID);
  }
  var tipos = {alt: 0, opt: 1, loop: 4};
  for (i = 0; i < frags.length; i++){ /* [tipo, primerMensaje, [[guarda, ultimoMensaje]...], ultimaLinea, derecha?] */
    var f = frags[i], top = Y(f[1]) - 28, prev = top, fe = newEl(p, "", "InteractionFragment", "", "", tipos[f[0]]);
    for (var k = 0; k < f[2].length; k++){ var fin = Y(f[2][k][1]) + (k == f[2].length - 1 ? (msgs[f[2][k][1] - 1][0] == msgs[f[2][k][1] - 1][1] ? 21 : 6) : 6); var pa = fe.Partitions.AddNew(f[2][k][0], ""); pa.Size = fin - prev; prev = fin; }
    fe.Update(); var izq = 320, der = cx[f[3]] + (f[4] || 60);
    place(d, fe, izq, top, der - izq, prev - top);
  }
  note(p, d, nota, 300 + PASO * vidas.length - 60, 40, 330, 150);
}
/* ---------- 07 Actividades: "a" actor, "s" sistema, "e" error que termina, "o" paso opcional ---------- */
function acti(p, titulo, quien, pasos, nota){
  var d = p.Diagrams.AddNew(titulo, "Activity"); d.Update(); p.Diagrams.Refresh();
  var y = 90, usadaA = 90, usadaS = 0, ant = null, guarda = "", carril = "a", ids = [], i;
  var nodo = function(n, tipo, x, yy, w, h, st){ var e = newEl(p, n, tipo, "", "", st); ids.push([e, x - w / 2, yy - h / 2, w, h]); return e; };
  var une = function(a, b, g){ var c = a.Connectors.AddNew("", "ControlFlow"); c.SupplierID = b.ElementID; if (g) c.TransitionGuard = g; c.Update(); };
  var sigue = function(e){ if (ant) une(ant, e, guarda); ant = e; guarda = ""; };
  sigue(nodo("Inicio", "StateNode", 210, 90, 24, 24, 100));
  for (i = 0; i < pasos.length; i++){
    var q = pasos[i], c = q[0] == "a" ? "a" : "s";
    if (c == carril || (c == "a" ? usadaA : usadaS) >= y) y += 85;
    carril = c; if (c == "a") usadaA = y; else usadaS = y;
    if (q[0] == "a") sigue(nodo(q[1], "Action", 210, y, 230, 54));
    else if (q[0] == "s") sigue(nodo(q[1], "Action", 600, y, 230, 54));
    else {
      sigue(nodo("", "Decision", 600, y, 40, 40));
      var dec = ant, lado = nodo(q[2], "Action", 920, y, 230, 54); une(dec, lado, q[1]); guarda = q[3];
      if (q[0] == "e"){ une(lado, nodo("Fin", "StateNode", 920, y + 72, 26, 26, 101)); usadaS = y; }
      else { y += 85; var mer = nodo("", "MergeNode", 600, y, 40, 40); une(lado, mer); une(dec, mer, q[3]); guarda = ""; ant = mer; usadaS = y; }
    }
  }
  y += 85; sigue(nodo("Fin", "StateNode", carril == "a" ? 210 : 600, y, 26, 26, 101));
  var H = y + 40; if (H < 60) H = 60;
  place(d, newEl(p, quien, "ActivityPartition"), 40, 30, 340, H, 50); place(d, newEl(p, "Sistema NettPlus", "ActivityPartition"), 380, 30, 700, H, 50);
  for (i = 0; i < ids.length; i++) place(d, ids[i][0], ids[i][1], ids[i][2], ids[i][3], ids[i][4], 1);
  note(p, d, nota, 40, H + 50, 700, 80);
}

function dinamicos5(K, T){
  var S = sub(findPkg(ROOT, "06 Diagramas de secuencia"), "Sprints 3 a 5", true), W = sub(findPkg(ROOT, "07 Diagramas de actividades"), "Sprints 3 a 5", true);
  var JEFE = "aplicarDepartamentoDelJefe()", b = "boundary", c = "control";
  var P = function(n, cod){ return ["P", ":" + n, b, "Código: " + cod]; }, C = function(n, cod){ return ["C", ":" + n, c, "Código: " + cod]; };
  var PC = "¿Periodo cerrado?";

  sec(S, "SD-06 Importar reportes complementarios", T.A, [P("PantallaCarga", "vistas/pantallas/importacion"), C("ControladorImportacion", "importacion_controlador.py; novedades_servicio.py; horarios_servicio.py"), ["I", K.imp], ["Z", K.cie], ["H", K.hor], ["N", K.nov], ["X", K.inc], ["E", K.ev]],
    [["A","P","seleccionarArchivo(tipo, archivo)"],["P","C","subirArchivo(archivo)"],["C","I","validarFormato(archivo)"],["I","C","formato válido",1],["C","I","crear(idUsuario, nombre)"],
     ["C","C","validarFila(fila)"],["C","Z","hayCerrado(desde, hasta)"],["Z","C","cerrado: Boolean",1],["C","X","registrar(fila, tipo, detalle)"],
     ["C","H","insertarLote(horarios)"],["C","N","registrar(solicitud)"],["C","I","cerrar(leidos, cargados, errores)"],["C","E","registrar(\"IMPORTACION\")"],["C","P","mostrarResultado(resumen)"],["P","A","resultado de la carga",1]],
    [["loop", 6, [["por cada fila", 9]], "X"], ["alt", 10, [["tipo = horarios", 10], ["tipo = solicitudes", 11]], "N"]],
    "Realiza: CU-10 Importar reportes complementarios\nRequisitos: RF-01-9, RF-01-10\nSe registra una incidencia si la fila está incompleta, repetida o toca un corte cerrado.\nUn archivo con formato no válido queda como FALLIDA (igual que en SD-02).");
  sec(S, "SD-07 Consultar indicadores de asistencia", T.U, [P("PantallaIndicadores", "vistas/pantallas/indicadores/tablero.html"), C("ControladorIndicadores", "indicadores_controlador.py"), ["Q", K.per], ["I", K.ind], ["R", K.reg], ["H", K.hor], ["N", K.nov]],
    [["A","P","consultarIndicadores(periodo, depto)"],["P","C","tablero(periodo, depto)"],["C","C",JEFE],["C","Q","periodoDe(fecha)"],["Q","C","inicio y fin del corte",1],
     ["C","I","evaluar(desde, hasta, depto)"],["I","R","marcaciones del corte"],["R","I","marcaciones vigentes",1],["I","H","horarios vigentes"],["H","I","jornadas y turnos",1],["I","N","listar(filtro)"],["N","I","permisos y horas extras",1],
     ["I","I","estadoDelDia()"],["I","C","totales, ranking y tendencia",1],["C","P","mostrarTablero(indicadores)"],["P","A","dashboard de indicadores",1]],
    [["opt", 3, [["rol = Jefe de área", 3]], "C", 170], ["loop", 13, [["por cada colaborador y día", 13]], "I", 130]],
    "Realiza: CU-04 Consultar indicadores de asistencia\nRequisitos: RF-03-1 a RF-03-6\nEl mismo cálculo alimenta Parte diario, Nómina, Alertas y Mi área.\nCódigo: estadisticas_servicio.evaluar");
  sec(S, "SD-08 Generar consolidado mensual", T.U, [P("PantallaNomina", "vistas/pantallas/nomina/resumen.html"), C("ControladorNomina", "nomina_controlador.py; cierre_servicio.evaluacion_nomina"), ["Q", K.per], ["Z", K.cie], ["I", K.ind], ["E", K.ev]],
    [["A","P","consultarNomina(periodo, depto)"],["P","C","resumen(periodo, depto)"],["C","Q","periodoDe(fecha)"],["Q","C","corte 21-20",1],["C","Z","hayCerrado(desde, hasta)"],["Z","C","cerrado: Boolean",1],
     ["C","Z","resumen"],["Z","C","nómina guardada al cerrar",1],["C","I","evaluar(desde, hasta, depto)"],["I","C","totales por colaborador",1],["C","P","mostrarNomina(filas, totales)"],["P","A","consolidado del corte",1],
     ["A","P","exportar(formato)"],["P","C","exportar(formato)"],["C","E","registrar(\"EXPORTACION\")"],["C","A","archivo Excel o PDF",1]],
    [["alt", 7, [["periodo cerrado", 8], ["periodo abierto", 10]], "I"]],
    "Realiza: CU-06 Generar consolidado mensual\nRequisitos: RF-04-2, RF-04-6, RF-04-7\nUn corte cerrado muestra las cifras guardadas, no las recalcula.\nPermiso ver_nomina: Contabilidad y Desarrollo organizacional.\nLa exportación es opcional.");
  sec(S, "SD-09 Revisar novedades pendientes", T.A, [P("PantallaNovedades", "vistas/pantallas/novedades/lista.html"), C("ControladorNovedades", "novedades_controlador.py; solicitudes_servicio.py"), ["N", K.nov], ["Z", K.cie], ["E", K.ev]],
    [["A","P","consultarNovedades(filtros)"],["P","C","lista(filtros)"],["C","N","listar(filtro)"],["N","C","novedades",1],["C","P","mostrarNovedades(novedades)"],["A","P","marcarRevisadas(ids)"],["P","C","revisar(ids)"],
     ["C","Z","hayCerrado(desde, hasta)"],["Z","C","cerrado: Boolean",1],["C","N","marcarRevisada()"],["C","E","registrar(\"NOVEDAD_REVISADA\")"],["C","P","mostrarAviso(cantidad)"],["P","A","novedades revisadas",1]],
    [["loop", 8, [["por cada novedad con decisión", 10]], "Z"]],
    "Realiza: CU-07 y Marcar novedad como revisada\nRequisitos: RF-04-3, RF-04-4 (SCRUM-44)\nLas pendientes de aprobación y las de un corte cerrado no se marcan.");
  sec(S, "SD-10 Corregir marcación", T.A, [P("PantallaMarcaciones", "vistas/pantallas/marcaciones/historial.html"), C("ControladorMarcaciones", "marcaciones_controlador.py; correccion_servicio.py"), ["R", K.reg], ["Z", K.cie], ["X", K.corr], ["E", K.ev]],
    [["A","P","corregir(accion, datos, motivo)"],["P","C","corregir(formulario)"],["C","R","existe(idColaborador, fecha, hora)"],["R","C","repetida: Boolean",1],["C","Z","hayCerrado(fecha, fecha)"],["Z","C","cerrado: Boolean",1],
     ["C","X","registrar(accion, motivo)"],["C","E","registrar(\"CORRECCION_MARCACION\")"],["C","P","mostrarAviso(\"Corrección guardada\")"],["C","P","mostrarError(motivo)"],["P","A","resultado",1]],
    [["alt", 7, [["datos válidos", 9], ["else", 10]], "E"]],
    "Realiza: CU-12 Registrar corrección de marcación\nRequisitos: RF-05-5, RF-05-6 (SCRUM-42)\nAgregar, modificar o anular. La marcación original nunca se borra.\nEl motivo es obligatorio.");
  sec(S, "SD-11 Administrar usuarios y roles", T.AD, [P("PantallaCuentas", "vistas/pantallas/cuentas"), C("ControladorCuentas", "cuentas_controlador.py; cuentas_servicio.py"), ["U", K.usu], ["R", K.rol], ["E", K.ev]],
    [["A","P","guardarUsuario(datos, rol)"],["P","C","editarUsuario(datos)"],["C","C","validarDatos()"],["C","U","crear(usuario, nombre, rol)"],["C","E","registrar(\"USUARIO_CREADO\")"],["C","P","mostrarClaveTemporal(clave)"],["P","A","cuenta creada",1],
     ["A","P","guardarRol(nombre, permisos)"],["P","C","editarRol(nombre, permisos)"],["C","R","guardarPermisos(codigos)"],["C","E","registrar(\"ROL_EDITADO\")"],["C","P","mostrarRoles()"],["P","A","permisos del rol actualizados",1]],
    [],
    "Realiza: CU-13 Administrar usuarios y roles\nRequisitos: RF-05-3, RF-05-4\nLa clave temporal se cambia en el primer ingreso.\nDesarrollo organizacional administra cuentas; los roles, solo el Administrador.");
  sec(S, "SD-12 Asignar turno", T.U, [P("PantallaHorarios", "vistas/pantallas/novedades/horarios.html"), C("ControladorTurnos", "turnos_controlador.py; turnos_servicio.py"), ["T", K.tur], ["Z", K.cie], ["X", K.sal], ["H", K.hor], ["E", K.ev]],
    [["A","P","asignar(turno, personas, desde)"],["P","C","asignar(formulario)"],["C","T","obtener(idTurno)"],["T","C","turno",1],["C","Z","hayCerrado(desde, hasta)"],["Z","C","cerrado: Boolean",1],
     ["C","X","estaFuera(idColaborador, desde)"],["X","C","fuera: Boolean",1],["C","H","chocaConTurno(turno, desde)"],["H","C","choca: Boolean",1],["C","H","asignarTurno(turno, desde)"],
     ["C","E","registrar(\"TURNO_ASIGNADO\")"],["C","P","mostrarAviso(asignados)"],["P","A","turno asignado",1]],
    [["loop", 7, [["por cada persona elegida", 11]], "H"]],
    "Realiza: CU-14 Asignar turnos\nRequisito: RF-01-10 y reunión con NetPlus\nSi la persona ya tiene ese turno se avisa y se omite.\nEl Jefe de área solo asigna a su departamento.\nNo hay cambios en un corte cerrado.");
  sec(S, "SD-13 Registrar y decidir solicitud", T.U, [P("PantallaNovedades", "vistas/pantallas/novedades/lista.html"), C("ControladorNovedades", "novedades_controlador.py; solicitudes_servicio.py"), ["Z", K.cie], ["X", K.sal], ["N", K.nov], ["E", K.ev]],
    [["A","P","registrar(persona, tipo, fechas)"],["P","C","registrar(formulario)"],["C","Z","hayCerrado(desde, hasta)"],["Z","C","cerrado: Boolean",1],["C","X","estaFuera(idColaborador, fecha)"],["X","C","fuera: Boolean",1],
     ["C","N","seCruza(tipo, desde, hasta)"],["N","C","repetida: Boolean",1],["C","N","registrar(tipo, fechas, motivo)"],["C","E","registrar(\"SOLICITUD_REGISTRADA\")"],
     ["A","P","decidir(novedad, decision)"],["P","C","decidir(idNovedad, decision)"],["C","N","decidir(estado)"],["C","E","registrar(\"SOLICITUD_DECIDIDA\")"],["C","P","mostrarAviso(resultado)"],["P","A","solicitud actualizada",1]],
    [["opt", 13, [["sigue PENDIENTE", 14]], "E"]],
    "Realiza: CU-15 y Aprobar o rechazar solicitud\nRequisito: RF-01-9 y reunión con NetPlus\nQuien puede aprobar la registra ya aprobada si quiere.\nUna solicitud aprobada justifica la falta o el atraso.");
  sec(S, "SD-14 Aprobar horas extras", T.U, [P("PantallaHorasExtras", "vistas/pantallas/area/extras.html"), C("ControladorArea", "area_controlador.py; solicitudes_servicio.py"), ["I", K.ind], ["Z", K.cie], ["N", K.nov], ["E", K.ev]],
    [["A","P","consultarExtras(periodo)"],["P","C","extras(periodo)"],["C","I","extrasDetectadas(desde, hasta)"],["I","C","tiempo trabajado de más",1],["C","P","mostrarExtras(filas)"],["A","P","decidir(persona, dia, decision)"],["P","C","decidirExtra(formulario)"],
     ["C","Z","hayCerrado(dia, dia)"],["Z","C","cerrado: Boolean",1],["C","I","extrasDetectadas(dia, dia)"],["I","C","horas recalculadas",1],["C","N","registrar(\"HORAS EXTRAS\", estado)"],["C","E","registrar(\"HORAS_EXTRAS_DECIDIDAS\")"],["C","P","mostrarAviso(horas)"],["P","A","decisión guardada",1]],
    [],
    "Realiza: CU-16 Aprobar horas extras\nRequisito: RF-03-4 y reunión con NetPlus\nLas horas se recalculan en el servidor: nunca se toman del formulario.\nSolo las aprobadas pasan a la nómina.");
  sec(S, "SD-15 Cerrar periodo de corte", T.A, [P("PantallaCierre", "vistas/pantallas/cierre/ver.html"), C("ControladorCierre", "cierre_controlador.py; cierre_servicio.py"), ["I", K.ind], ["N", K.nov], ["Z", K.cie], ["E", K.ev]],
    [["A","P","cerrarPeriodo(observacion)"],["P","C","cerrar(periodo, observacion)"],["C","I","evaluar(desde, hasta)"],["I","C","totales y pendientes",1],["C","N","listar(sin revisar)"],["N","C","novedades sin revisar",1],
     ["C","Z","cerrar(observacion, resumen)"],["C","E","registrar(\"PERIODO_CERRADO\")"],["C","P","mostrarAviso(\"Periodo cerrado\")"],["C","P","mostrarError(motivo)"],["P","A","estado del periodo",1]],
    [["alt", 7, [["se puede cerrar", 9], ["else", 10]], "E"]],
    "Realiza: CU-18 Cerrar periodo de corte\nRequisitos: RF-04-2, RF-04-3 (SCRUM-43)\nEl corte ya terminó y, si hay pendientes, se explicó por qué.\nresumen = nómina en ese momento.\nReabrir: reabrir(motivo) y evento PERIODO_REABIERTO.");
  sec(S, "SD-16 Registrar salida de colaborador", T.A, [P("PantallaFicha", "vistas/pantallas/personal/ficha.html"), C("ControladorPersonal", "personal_controlador.py; salidas_servicio.py"), ["K", K.col], ["R", K.reg], ["Z", K.cie], ["X", K.sal], ["E", K.ev]],
    [["A","P","registrarSalida(ultimoDia, motivo)"],["P","C","registrarSalida(formulario)"],["C","K","obtener(idColaborador)"],["K","C","colaborador",1],["C","R","ultimaMarcacion()"],["R","C","fecha",1],["C","Z","hayCerrado(desde, hasta)"],["Z","C","cerrado: Boolean",1],
     ["C","X","registrar(fechaSalida, motivo)"],["C","E","registrar(\"SALIDA_REGISTRADA\")"],["C","P","mostrarAviso(\"Salida registrada\")"],["C","P","mostrarError(motivo)"],["P","A","ficha actualizada",1]],
    [["alt", 9, [["datos válidos", 11], ["else", 12]], "E"]],
    "Realiza: CU-19 Registrar salida de colaborador\nRequisito: RF-02-2\nNo válido: marcaciones posteriores o corte cerrado.\nNo se elimina a la persona: cuenta hasta su último día.\nSi vuelve: reactivar(fechaRegreso) y evento COLABORADOR_REACTIVADO.");
  log("secuencia ok");

  var USR = "Usuario (Asistente o Jefe de área)", RH = "Asistente de RR.HH.", LIM = ["o", "Jefe de área", "Limitar a su departamento", "otro rol"];
  acti(W, "AD-06 Importar reportes complementarios", RH, [["a","Elegir el tipo de reporte y el archivo Excel o CSV"],["s","Validar formato y columnas obligatorias"],["e","formato no válido","Registrar la carga FALLIDA y mostrar el motivo","formato válido"],["s","Crear el registro de importación"],["s","Validar cada fila: datos, fechas y periodo abierto"],["o","fila con error","Registrar incidencia","fila válida"],["s","Guardar solo las filas válidas"],["s","Cerrar la importación y registrar evento de auditoría"],["a","Revisar resultado e incidencias"]],
    "Realiza: CU-10 · RF-01-9, RF-01-10 · Código: novedades_servicio.py, horarios_servicio.py.");
  acti(W, "AD-07 Consultar indicadores de asistencia", "Usuario (Asistente, Jefe de área o Desarrollo org.)", [["a","Elegir periodo de corte y departamento"],["s","Validar sesión y permiso"],LIM,["s","Obtener marcaciones, horarios, turnos y permisos del corte"],["s","Decidir el estado de cada persona en cada día"],["s","Calcular asistencia, puntualidad, horas extras y tendencia"],["s","Mostrar el dashboard"],["a","Revisar indicadores"]],
    "Realiza: CU-04 · RF-03-1 a RF-03-6 · Código: indicadores_controlador.py, estadisticas_servicio.evaluar.");
  acti(W, "AD-08 Generar consolidado mensual", "Usuario (Contabilidad o Desarrollo org.)", [["a","Elegir periodo de corte"],["s","Calcular el corte 21-20"],["o","periodo cerrado","Usar la nómina guardada al cerrar","periodo abierto: se calcula"],["s","Sumar días, faltas, atrasos y horas extras por colaborador"],["s","Mostrar el consolidado y quién está listo"],["o","pide el archivo","Generar Excel o PDF y registrar la exportación","solo consulta"],["a","Usar el consolidado para la nómina"]],
    "Realiza: CU-06 · RF-04-2, RF-04-6, RF-04-7 · Código: nomina_controlador.py, cierre_servicio.evaluacion_nomina.");
  acti(W, "AD-09 Revisar novedades pendientes", RH, [["a","Filtrar novedades por tipo, estado o fecha"],["s","Mostrar novedades"],["a","Elegir las que ya revisó"],["e","pendiente o corte cerrado","No marcarla y avisar","tiene decisión"],["s","Marcar como revisada con usuario y fecha"],["s","Registrar evento de auditoría"],["a","Ver novedades revisadas"]],
    "Realiza: CU-07 · RF-04-3, RF-04-4 (SCRUM-44) · Código: solicitudes_servicio.revisar.");
  acti(W, "AD-10 Corregir marcación", RH, [["a","Elegir agregar, modificar o anular y escribir el motivo"],["s","Validar motivo, fecha, hora y alcance"],["e","datos no válidos","Mostrar el motivo del error","datos válidos"],["s","Guardar la corrección sin cambiar la marcación original"],["s","Registrar evento de auditoría con el antes y el después"],["s","Recalcular asistencia y alertas"],["a","Ver la marcación corregida"]],
    "Realiza: CU-12 · RF-05-5, RF-05-6 (SCRUM-42) · Código: correccion_servicio.registrar_correccion.");
  acti(W, "AD-11 Administrar usuarios y roles", "Administrador o Desarrollo org.", [["a","Escribir datos de la cuenta, rol y departamento"],["s","Validar usuario único, rol y departamento"],["e","datos no válidos","Mostrar los errores","datos válidos"],["s","Guardar la cuenta"],["o","cuenta nueva","Generar contraseña temporal","cuenta existente"],["s","Registrar evento de auditoría"],["a","Entregar el usuario a la persona"]],
    "Realiza: CU-13 · RF-05-4 · Código: cuentas_controlador.py, cuentas_servicio.py. Los permisos de cada rol los cambia solo el Administrador.");
  acti(W, "AD-12 Asignar turno", USR, [["a","Elegir turno, personas y fechas"],["s","Validar fechas, alcance y periodo abierto"],["e","datos no válidos","Mostrar el motivo del error","datos válidos"],["s","Comparar con los turnos de cada persona"],["o","ya tiene ese turno","Omitir a la persona y avisar","sin choque"],["s","Copiar el turno en el horario de las demás personas"],["s","Registrar evento de auditoría"],["a","Ver los horarios actualizados"]],
    "Realiza: CU-14 · RF-01-10 y reunión con NetPlus · Código: turnos_servicio.asignar.");
  acti(W, "AD-13 Registrar y decidir solicitud", USR, [["a","Escribir persona, tipo, fechas y motivo"],["s","Validar fechas, alcance y periodo abierto"],["e","datos no válidos","Mostrar el motivo del error","datos válidos"],["s","Guardar la solicitud como PENDIENTE o APROBADA"],["s","Registrar evento de auditoría"],["o","quedó PENDIENTE","Aprobar o rechazar (con permiso)","quedó APROBADA"],["s","Recalcular la asistencia"],["a","Ver el estado de la solicitud"]],
    "Realiza: CU-15 · RF-01-9 y reunión con NetPlus · Código: solicitudes_servicio.registrar y decidir.");
  acti(W, "AD-14 Aprobar horas extras", USR, [["a","Abrir Horas extras del corte"],["s","Detectar tiempo trabajado de más según jornada y turnos"],["s","Mostrar las horas por decidir"],["a","Aprobar o rechazar con un motivo"],["s","Recalcular las horas de ese día"],["e","ya no se puede decidir","Mostrar el motivo del error","siguen por decidir"],["s","Guardar la decisión como novedad"],["s","Registrar evento de auditoría"],["a","Ver las horas aprobadas"]],
    "Realiza: CU-16 · RF-03-4 y reunión con NetPlus · Código: solicitudes_servicio.extras_detectadas y decidir_extra.");
  acti(W, "AD-15 Cerrar periodo de corte", "Asistente de RR.HH. o Desarrollo org.", [["a","Elegir el corte"],["s","Mostrar lo que falta resolver"],["a","Pedir el cierre"],["e","no se puede cerrar","Mostrar el motivo del error","se puede cerrar"],["s","Contar los asuntos sin resolver"],["o","hay pendientes","Exigir una observación","sin pendientes"],["s","Guardar la nómina de ese momento"],["s","Bloquear los cambios de esas fechas"],["s","Registrar evento de auditoría"],["a","Entregar la nómina cerrada"]],
    "Realiza: CU-18 · RF-04-2, RF-04-3 (SCRUM-43) · Código: cierre_servicio.cerrar. Para corregir se reabre con un motivo.");
  acti(W, "AD-16 Registrar salida de colaborador", RH, [["a","Abrir la ficha y escribir último día y motivo"],["s","Revisar marcaciones posteriores y periodo abierto"],["e","no se puede registrar","Mostrar el motivo del error","se puede registrar"],["s","Guardar la salida sin borrar a la persona"],["s","Registrar evento de auditoría"],["s","Dejar de evaluar los días posteriores"],["o","la persona vuelve","Reactivar desde la fecha de regreso","no vuelve"],["a","Consultar su historial cuando haga falta"]],
    "Realiza: CU-19 · RF-02-2 · Código: salidas_servicio.registrar y reactivar.");
  log("actividades ok");
}

function main(){
  var raiz = Repository.Models.GetAt(0);
  for (var i = 0; i < raiz.Packages.Count; i++) if (raiz.Packages.GetAt(i).Name.indexOf("NettPlus v2") == 0) ROOT = raiz.Packages.GetAt(i);
  if (!ROOT) throw new Error("no está el paquete NettPlus v2");
  var fso = new ActiveXObject("Scripting.FileSystemObject"); if (!fso.FolderExists(OUT)) fso.CreateFolder(OUT);
  var K = clases5(), T = casos5(); dinamicos5(K, T);
  if (ROOT.Name != "NettPlus v2 - Sprint 5"){ ROOT.Name = "NettPlus v2 - Sprint 5"; ROOT.Update(); }
  Repository.RefreshModelView(ROOT.PackageID);
  var pi = Repository.GetProjectInterface();
  (function rec(p){
    for (var a = 0; a < p.Diagrams.Count; a++){ var dd = p.Diagrams.GetAt(a);
      try { pi.PutDiagramImageToFile(pi.GUIDtoXML(dd.DiagramGUID), OUT + dd.Name.replace(/[\\\/:*?"<>|]/g, "_") + ".png", 1); } catch(ex){ log("img " + ex.message); } }
    for (var q = 0; q < p.Packages.Count; q++) rec(p.Packages.GetAt(q));
  })(ROOT);
}
var PASO_ACT = "";
try { main(); log("LISTO"); } catch(e){ log("ERROR en [" + PASO_ACT + "] " + e.message + " n=" + e.number + " ea=" + Repository.GetLastError()); }
var s2 = new ActiveXObject("ADODB.Stream"); s2.Type = 2; s2.Charset = "utf-8"; s2.Open(); s2.WriteText(LOG.join("\r\n")); s2.SaveToFile(OUT + "log.txt", 2); s2.Close();
Session.Output(LOG.join(" | "));
