# Reservas de pistas en PHP 🎾

> 🚧 **En curso** — día 2 de 3 (21-23 dic 2026). Ver [PLAN.md](PLAN.md). Mañana: lista de
> espera, exportar a calendario (`.ics`), estadísticas de ocupación e ingresos y CSV.

Aplicación web para reservar las pistas de un polideportivo, escrita en **PHP puro +
SQLite**, sin frameworks, sin dependencias y sin JavaScript.

## Qué hace (por ahora)

- **Agenda del día** en cuadrícula: una columna por pista y los turnos libres, ocupados y
  tuyos. Se puede cambiar de día (hasta 14 días vista) y filtrar por deporte. Es pública,
  pero nunca enseña quién ha reservado.
- **Cuentas de socio**: registro, entrada y salida. Tras 5 contraseñas falladas, ese correo
  queda bloqueado 15 minutos.
- **Reservar** uno o dos turnos seguidos. Cada pista tiene su horario, su duración de turno
  (60 o 90 minutos) y su precio.
- **Mis reservas**: las pendientes, el historial y el botón de cancelar. Si la administración
  cancela una reserva, el socio ve el motivo.
- **Administración** (solo con rol `admin`):
  - **Reservas del día** con el nombre y el correo de cada socio, el total en euros y un
    botón para cancelar cualquier reserva que no haya empezado, sin plazo pero con motivo.
    En la agenda, la administración también ve el nombre en cada hueco ocupado.
  - **Pistas**: crear, editar (horario, duración del turno, precio) y activar/desactivar.
    No se puede desactivar una pista con reservas pendientes.
  - **Cierres**: horas sin reservas (mantenimiento, festivos, torneos) en una pista o en
    todo el polideportivo; vacío = el día entero. Si el cierre pisa reservas, hay que
    marcar «Cancelar las reservas afectadas». En la agenda salen rayados con el motivo.
  - **Reservas fijas**: algo que se repite cada semana («Escuela de pádel, los miércoles de
    18:00 a 19:30, de enero a marzo»). Primero una **vista previa** con los días libres y
    los días en conflicto (ya reservados o cerrados) y, al confirmar, se reservan de golpe
    todos los libres. Se pueden anular: se liberan los días que quedan.

### Reglas

| Regla | Valor |
|-------|-------|
| Antelación máxima | 14 días |
| Turnos seguidos por reserva | 2 |
| Reservas pendientes por socio | 3 |
| Plazo para cancelar | hasta 2 horas antes |
| Dos reservas del mismo socio a la misma hora | no |

Son constantes al principio de `src/Reservas.php`.

## Cómo ejecutarlo

Necesitas PHP 8.1+ con las extensiones `pdo_sqlite` y `mbstring`.

```bash
php bin/demo.php        # opcional: 20 socios y reservas inventadas
./iniciar.sh            # o: php -S localhost:8000 -t public public/index.php
```

Abre <http://localhost:8000>. Con los datos de demo puedes entrar con
`demo1@example.com` / `demo-1234`, o crear tu propia cuenta.

Para la administración, crea una cuenta de administrador desde la terminal (no hay ninguna
página web para hacerse admin):

```bash
php bin/crear-admin.php recepcion@example.com "Recepción"   # pide la contraseña
php bin/crear-admin.php demo1@example.com                    # o convierte en admin una cuenta existente
```

La base de datos se crea sola en `datos/reservas.sqlite`. Para usar otra:
`RESERVAS_DB=/tmp/otra.sqlite ./iniciar.sh`.

### Tests

```bash
php tests/ejecutar.php            # todos (72)
php tests/ejecutar.php cancelar   # solo los que llevan "cancelar" en el nombre
```

## La parte interesante: dos personas, un hueco

Comprobar que el hueco está libre y guardar la reserva son **dos** pasos. Si dos peticiones
llegan a la vez, las dos pueden ver el hueco libre antes de que ninguna haya guardado, y la
pista acaba reservada dos veces. Se evita con dos barreras:

1. **`BEGIN IMMEDIATE`** (`BaseDatos::transaccion`): coge el permiso de escritura *antes* de
   comprobar. La segunda petición espera su turno y, cuando le toca, ya ve el hueco ocupado.
2. **Triggers en la base de datos**: rechazan cualquier reserva activa que pise a otra,
   aunque el código PHP tuviera un fallo.

Un test lanza 8 procesos de PHP contra el mismo turno en el mismo instante y comprueba que
gana uno y los otros 7 reciben el aviso de "ocupado". Cambiando `BEGIN IMMEDIATE` por
`BEGIN`, ese test falla.

Los cierres siguen la misma idea: además de la comprobación en PHP, otro trigger
(`reservas_fuera_de_cierres`) rechaza cualquier reserva que caiga dentro de un cierre.

Dos intervalos se pisan si `inicio_a < fin_b` y `fin_a > inicio_b`. Con `<` estricto, una
reserva de 10:00 a 11:00 y otra de 11:00 a 12:00 pueden convivir.

## Administración: cómo está hecha

- **Permisos**: el rol se guarda en la tabla `usuarios` y se vuelve a leer en **cada
  petición**; quitarle el rol a alguien tiene efecto en su siguiente clic. Cada ruta de
  `/admin` llama a `exigirAdmin()`: sin sesión manda a entrar y con sesión de socio da 403.
- **Migraciones**: la versión 2 del esquema añade las tablas `cierres` y `fijas` y tres
  columnas a `reservas` (`fija_id`, `motivo`, `cancelada_por`) con `ALTER TABLE`. Una base
  de datos creada ayer se actualiza sola al arrancar, sin perder nada.
- **Transacciones anidables**: crear un cierre cancela reservas, y cancelar ya abre su propia
  transacción. SQLite no admite `BEGIN` dentro de `BEGIN`, así que `BaseDatos::transaccion`
  recuerda qué conexiones tienen una abierta y, dentro, solo ejecuta el código: o se
  guarda todo o no se guarda nada.
- **Reservas fijas**: se guardan como reservas normales (con `fija_id`), así la agenda, los
  triggers y la comprobación de huecos funcionan sin cambios. El precio es proporcional a lo
  que duran (2 h en una pista de turnos de 60 min a 10 € = 20 €). Al confirmar se vuelve a
  planificar dentro de la transacción, por si alguien reservó entre la vista previa y el clic.
- **Cierres en la agenda**: un cierre general y otro de una pista pueden solaparse, y la
  cuadrícula necesita tramos que no se pisen; `Cierres::delDia` los recorta al horario de
  cada pista y fusiona los que se tocan antes de mezclarlos con las reservas.

## Estructura

```
public/index.php     controlador frontal: todas las peticiones entran aquí
public/estilos.css   CSS con modo claro/oscuro
src/
  App.php            rutas y lo que hace cada página
  Reservas.php       reglas para reservar y cancelar
  Agenda.php         convierte pistas + reservas en la cuadrícula del día
  Usuarios.php       registro, entrada y bloqueo por intentos
  Pistas.php         consultas de pistas y su gestión (validación, precios en euros)
  Cierres.php        cierres: crear, quitar y prepararlos para la agenda
  Fijas.php          reservas fijas semanales: vista previa, crear y anular
  BaseDatos.php      esquema, migraciones y transacciones
  Hora.php           fechas y horas (minutos desde medianoche)
  Csrf, Vista, Respuesta y las excepciones
vistas/              plantillas HTML (las de administración empiezan por admin-)
bin/demo.php         datos inventados
bin/crear-admin.php  crea una cuenta de administrador
tests/               72 tests con reloj fijo y base de datos en memoria
```
