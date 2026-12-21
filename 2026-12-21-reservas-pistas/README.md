# Reservas de pistas en PHP 🎾

> 🚧 **En curso** — día 1 de 3 (21-23 dic 2026). Ver [PLAN.md](PLAN.md).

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
- **Mis reservas**: las pendientes, el historial y el botón de cancelar.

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

La base de datos se crea sola en `datos/reservas.sqlite`. Para usar otra:
`RESERVAS_DB=/tmp/otra.sqlite ./iniciar.sh`.

### Tests

```bash
php tests/ejecutar.php            # todos (45)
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

Dos intervalos se pisan si `inicio_a < fin_b` y `fin_a > inicio_b`. Con `<` estricto, una
reserva de 10:00 a 11:00 y otra de 11:00 a 12:00 pueden convivir.

## Estructura

```
public/index.php     controlador frontal: todas las peticiones entran aquí
public/estilos.css   CSS con modo claro/oscuro
src/
  App.php            rutas y lo que hace cada página
  Reservas.php       reglas para reservar y cancelar
  Agenda.php         convierte pistas + reservas en la cuadrícula del día
  Usuarios.php       registro, entrada y bloqueo por intentos
  Pistas.php         consultas de pistas
  BaseDatos.php      esquema, migraciones y transacciones
  Hora.php           fechas y horas (minutos desde medianoche)
  Csrf, Vista, Respuesta y las excepciones
vistas/              plantillas HTML
bin/demo.php         datos inventados
tests/               45 tests con reloj fijo y base de datos en memoria
```
