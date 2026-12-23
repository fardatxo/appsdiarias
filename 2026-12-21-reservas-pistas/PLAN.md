# PLAN — reservas-pistas

## Descripción

Aplicación web para **reservar las pistas de un polideportivo** (pádel, tenis, fútbol sala,
bádminton) en PHP puro con SQLite. Los socios crean su cuenta, ven la agenda de cada día,
reservan un hueco y lo cancelan si no pueden ir; la persona que lleva el polideportivo
gestiona las pistas y ve quién viene.

Subida de nivel respecto al tablero Kanban, el anterior proyecto en PHP: aquí hay **usuarios**
(contraseñas, sesiones, permisos), **tiempo** (horarios, solapes, plazos) y **concurrencia**
(dos personas que pulsan "Reservar" a la vez).

Proyecto del bloque A (lunes a miércoles): 3 hitos, uno por día.

## Tecnologías

- PHP 8.1 o superior, sin frameworks ni Composer
- SQLite con PDO: transacciones, triggers y migraciones
- HTML y CSS sin JavaScript
- Tests con un mini runner propio (sin PHPUnit)

## Hitos

- [x] **Día 1 (lun 2026-12-21)** — Base que ya funciona: esquema con migraciones, registro y
  entrada (hash bcrypt, sesión renovada, bloqueo tras 5 fallos), agenda diaria en cuadrícula
  con filtro por deporte, reservar 1 o 2 turnos con todas las reglas, mis reservas, cancelar,
  transacción inmediata + trigger contra solapes, datos de demo y 45 tests (uno lanza 8
  procesos a la vez contra el mismo turno).
- [x] **Día 2 (mar 2026-12-22)** — Administración: script para crear un administrador, permisos
  por rol, crear/editar/desactivar pistas, cierres (mantenimiento, festivos) que bloquean
  huecos, agenda con el nombre de cada socio, cancelar cualquier reserva con motivo, y
  reservas semanales fijas (p. ej. una escuela) que avisan de los días en conflicto.
  *Hecho el 2026-12-22:* migración v2 (tablas `fijas` y `cierres`, trigger que tampoco deja
  reservar en un cierre), transacciones anidables, vista previa de las reservas fijas antes
  de confirmar, cierres que se fusionan y recortan para la agenda, y 27 tests nuevos (72).
- [x] **Día 3 (mié 2026-12-23)** — Lista de espera con asignación automática al cancelar,
  exportar una reserva al calendario (`.ics`), estadísticas de ocupación e ingresos por pista
  y franja, exportar a CSV, pulido, más tests y README final.
  *Hecho el 2026-12-23:* migración v3 (tabla `esperas`), aviso `alLiberar` de Reservas a la
  lista de espera dentro de la misma transacción (cancelación del socio, de la administración,
  de un cierre o al anular una fija), cola por orden de llegada que se salta a quien no puede
  reservar, sin reservas "por sorpresa" a menos de 2 h, cierres que se guardan antes de
  cancelar para no reasignar huecos cerrados, `.ics` en UTC con plegado de líneas por bytes y
  alarma, estadísticas por pista, hora y día de la semana restando cierres, CSV con BOM y
  protección contra inyección de fórmulas, y 24 tests nuevos (96).
