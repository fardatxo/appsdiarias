<?php
declare(strict_types=1);

namespace Reservas;

use Closure;
use DateTimeImmutable;
use PDO;

/** Rutas de la aplicación y lo que hace cada página. */
final class App
{
    private Usuarios $usuarios;
    private Pistas $pistas;
    private Reservas $reservas;
    private Cierres $cierres;
    private Fijas $fijas;
    private Vista $vista;
    private DateTimeImmutable $ahora;
    private ?array $usuario = null;

    /** @param ?Closure $reloj devuelve la hora actual; los tests ponen aquí un reloj fijo */
    public function __construct(PDO $pdo, string $carpetaVistas, private ?Closure $reloj = null)
    {
        $this->usuarios = new Usuarios($pdo);
        $this->pistas = new Pistas($pdo);
        $this->reservas = new Reservas($pdo, $this->pistas);
        $this->cierres = new Cierres($pdo, $this->reservas);
        $this->fijas = new Fijas($pdo, $this->pistas, $this->reservas);
        $this->vista = new Vista($carpetaVistas);
    }

    public function manejar(string $metodo, string $uri, array $post = []): Respuesta
    {
        $this->ahora = $this->reloj ? ($this->reloj)() : new DateTimeImmutable();
        $id = $_SESSION['usuario_id'] ?? null;
        $this->usuario = $id === null ? null : $this->usuarios->buscar($id);

        try {
            $ruta = rawurldecode((string) parse_url($uri, PHP_URL_PATH));
            parse_str((string) parse_url($uri, PHP_URL_QUERY), $get);
            if ($metodo === 'POST') {
                Csrf::comprobar($post);
            }
            return $this->despachar($metodo === 'HEAD' ? 'GET' : $metodo, $ruta, $get, $post);
        } catch (SesionNecesaria $e) {
            return $this->avisar('error', 'Entra en tu cuenta para continuar.', '/entrar?volver=' . rawurlencode($e->volver));
        } catch (ErrorHttp $e) {
            return $this->pagina('error', 'Error ' . $e->estado, ['codigo' => $e->estado, 'mensaje' => $e->getMessage()], $e->estado);
        }
    }

    private function despachar(string $metodo, string $ruta, array $get, array $post): Respuesta
    {
        $rutas = [
            ['GET', '#^/$#', fn () => $this->agenda($get)],
            ['GET', '#^/reservar$#', fn () => $this->formularioReserva($get)],
            ['POST', '#^/reservas$#', fn () => $this->crearReserva($post)],
            ['GET', '#^/mis-reservas$#', fn () => $this->misReservas()],
            ['POST', '#^/reservas/(\d{1,15})/cancelar$#', fn (string $id) => $this->cancelar((int) $id)],
            ['GET', '#^/registro$#', fn () => $this->formularioAcceso('registro', $get)],
            ['POST', '#^/registro$#', fn () => $this->registrar($post)],
            ['GET', '#^/entrar$#', fn () => $this->formularioAcceso('entrar', $get)],
            ['POST', '#^/entrar$#', fn () => $this->entrar($post)],
            ['POST', '#^/salir$#', fn () => $this->salir()],
            // Administración: todas estas rutas exigen rol de administrador
            ['GET', '#^/admin$#', fn () => $this->adminDia($get)],
            ['POST', '#^/admin/reservas/(\d{1,15})/cancelar$#', fn (string $id) => $this->adminCancelar((int) $id, $post)],
            ['GET', '#^/admin/pistas$#', fn () => $this->adminPistas()],
            ['POST', '#^/admin/pistas$#', fn () => $this->adminGuardarPista(null, $post)],
            ['GET', '#^/admin/pistas/(\d{1,15})$#', fn (string $id) => $this->adminPista((int) $id)],
            ['POST', '#^/admin/pistas/(\d{1,15})$#', fn (string $id) => $this->adminGuardarPista((int) $id, $post)],
            ['POST', '#^/admin/pistas/(\d{1,15})/activa$#', fn (string $id) => $this->adminActivarPista((int) $id, $post)],
            ['GET', '#^/admin/cierres$#', fn () => $this->adminCierres()],
            ['POST', '#^/admin/cierres$#', fn () => $this->adminCrearCierre($post)],
            ['POST', '#^/admin/cierres/(\d{1,15})/borrar$#', fn (string $id) => $this->adminBorrarCierre((int) $id)],
            ['GET', '#^/admin/fijas$#', fn () => $this->adminFijas()],
            ['POST', '#^/admin/fijas$#', fn () => $this->adminCrearFija($post)],
            ['POST', '#^/admin/fijas/(\d{1,15})/anular$#', fn (string $id) => $this->adminAnularFija((int) $id)],
        ];
        $existe = false;
        foreach ($rutas as [$metodoRuta, $patron, $accion]) {
            if (preg_match($patron . 'D', $ruta, $partes)) {
                if ($metodoRuta === $metodo) {
                    return $accion(...array_slice($partes, 1));
                }
                $existe = true;
            }
        }
        throw $existe
            ? new ErrorHttp(405, 'Esa página no admite este tipo de petición.')
            : new ErrorHttp(404, 'Esta página no existe.');
    }

    // ---------- Agenda y reservas ----------

    private function agenda(array $get): Respuesta
    {
        $hoy = $this->ahora->format('Y-m-d');
        $ultimo = Hora::sumarDias($hoy, Reservas::DIAS_ANTELACION);
        $fecha = self::texto($get, 'fecha');
        // Fuera del rango reservable no hay nada que enseñar: se vuelve a hoy
        if (!Hora::fechaValida($fecha) || $fecha < $hoy || $fecha > $ultimo) {
            $fecha = $hoy;
        }
        $deportes = $this->pistas->deportes();
        $deporte = self::texto($get, 'deporte');
        $deporte = in_array($deporte, $deportes, true) ? $deporte : '';

        $pistas = $this->pistas->activas($deporte);
        return $this->pagina('agenda', 'Pistas libres', [
            'fecha' => $fecha,
            'dias' => array_map(fn (int $n): string => Hora::sumarDias($hoy, $n), range(0, Reservas::DIAS_ANTELACION)),
            'deportes' => $deportes,
            'deporte' => $deporte,
            'pistas' => $pistas,
            'cuadricula' => Agenda::cuadricula(
                $pistas,
                Agenda::mezclar($this->reservas->delDia($fecha), $this->cierres->delDia($fecha, $pistas)),
                $fecha, $this->usuario['id'] ?? null, $this->ahora
            ),
            // Solo la administración ve quién ha reservado cada hueco
            'verNombres' => Usuarios::esAdmin($this->usuario),
        ]);
    }

    private function formularioReserva(array $get): Respuesta
    {
        $pista = $this->pistas->buscar((int) self::texto($get, 'pista'));
        $fecha = self::texto($get, 'fecha');
        $inicio = Hora::minutos(self::texto($get, 'inicio'));
        if ($pista === null || !$pista['activa'] || $inicio === null) {
            throw new ErrorHttp(404, 'Ese turno no existe.');
        }
        $this->exigirSesion('/reservar?' . http_build_query(['pista' => $pista['id'], 'fecha' => $fecha, 'inicio' => Hora::texto($inicio)]));
        try {
            $this->reservas->comprobarHorario($pista, $fecha, $inicio, 1, $this->ahora);
            if ($cierre = $this->reservas->cierreQuePisa($pista['id'], $fecha, $inicio, $inicio + $pista['turno'])) {
                throw new ErrorReserva('La pista está cerrada a esa hora: ' . $cierre['motivo'] . '.');
            }
            $libres = $this->reservas->turnosLibres($pista, $fecha, $inicio);
            if ($libres === 0) {
                throw new ErrorReserva('Ese hueco ya está reservado. Elige otro.');
            }
        } catch (ErrorReserva $e) {
            return $this->avisar('error', $e->getMessage(), self::enlaceDia($fecha));
        }
        return $this->pagina('reservar', 'Confirmar reserva', compact('pista', 'fecha', 'inicio', 'libres'));
    }

    private function crearReserva(array $post): Respuesta
    {
        $fecha = self::texto($post, 'fecha');
        $usuario = $this->exigirSesion(self::enlaceDia($fecha));
        try {
            $inicio = Hora::minutos(self::texto($post, 'inicio')) ?? throw new ErrorReserva('La hora no es válida.');
            $this->reservas->crear(
                $usuario['id'], (int) self::texto($post, 'pista'), $fecha, $inicio, (int) self::texto($post, 'turnos'), $this->ahora
            );
        } catch (ErrorReserva $e) {
            return $this->avisar('error', $e->getMessage(), self::enlaceDia($fecha));
        }
        return $this->avisar('ok', 'Reserva hecha para el ' . Hora::fechaLarga($fecha) . ' a las ' . Hora::texto($inicio) . '.', '/mis-reservas');
    }

    private function misReservas(): Respuesta
    {
        $usuario = $this->exigirSesion('/mis-reservas');
        return $this->pagina('mis-reservas', 'Mis reservas', [
            'pendientes' => $this->reservas->pendientes($usuario['id'], $this->ahora),
            'historial' => $this->reservas->historial($usuario['id'], $this->ahora),
            'ahora' => $this->ahora,
        ]);
    }

    private function cancelar(int $id): Respuesta
    {
        $usuario = $this->exigirSesion('/mis-reservas');
        try {
            $this->reservas->cancelar($id, $usuario['id'], $this->ahora);
        } catch (ErrorReserva $e) {
            return $this->avisar('error', $e->getMessage(), '/mis-reservas');
        }
        return $this->avisar('ok', 'Reserva cancelada. El hueco vuelve a estar libre.', '/mis-reservas');
    }

    // ---------- Administración ----------

    /** Reservas de un día con el nombre de cada socio, para controlar quién viene. */
    private function adminDia(array $get): Respuesta
    {
        $this->exigirAdmin('/admin');
        $fecha = self::texto($get, 'fecha');
        $fecha = Hora::fechaValida($fecha) ? $fecha : $this->ahora->format('Y-m-d');
        return $this->pagina('admin-dia', 'Administración', [
            'fecha' => $fecha,
            'reservas' => $this->reservas->listadoDelDia($fecha),
            'ahora' => $this->ahora,
        ]);
    }

    private function adminCancelar(int $id, array $post): Respuesta
    {
        $admin = $this->exigirAdmin('/admin');
        $volver = '/admin?fecha=' . rawurlencode(self::texto($post, 'fecha'));
        try {
            $this->reservas->cancelarComoAdmin($id, $admin['id'], self::texto($post, 'motivo'), $this->ahora);
        } catch (ErrorReserva $e) {
            return $this->avisar('error', $e->getMessage(), $volver);
        }
        return $this->avisar('ok', 'Reserva cancelada. El socio verá el motivo en su historial.', $volver);
    }

    private function adminPistas(array $errores = [], array $valores = []): Respuesta
    {
        $this->exigirAdmin('/admin/pistas');
        $valores += ['apertura' => '09:00', 'cierre' => '22:00', 'turno' => '60'];
        return $this->pagina('admin-pistas', 'Pistas', [
            'pistas' => $this->pistas->todas(), 'errores' => $errores, 'valores' => $valores,
        ], $errores ? 422 : 200);
    }

    private function adminPista(int $id, array $errores = [], ?array $valores = null): Respuesta
    {
        $this->exigirAdmin("/admin/pistas/$id");
        $pista = $this->pistas->buscar($id) ?? throw new ErrorHttp(404, 'Esa pista no existe.');
        $valores ??= [
            'nombre' => $pista['nombre'], 'deporte' => $pista['deporte'],
            'apertura' => Hora::texto($pista['apertura']), 'cierre' => Hora::texto($pista['cierre']),
            'turno' => (string) $pista['turno'], 'precio' => number_format($pista['precio'] / 100, 2, ',', ''),
        ];
        return $this->pagina('admin-pista', 'Editar ' . $pista['nombre'], compact('pista', 'errores', 'valores'), $errores ? 422 : 200);
    }

    private function adminGuardarPista(?int $id, array $post): Respuesta
    {
        $this->exigirAdmin('/admin/pistas');
        if ($id !== null && $this->pistas->buscar($id) === null) {
            throw new ErrorHttp(404, 'Esa pista no existe.');
        }
        try {
            $this->pistas->guardar($id, $post);
        } catch (ErrorValidacion $e) {
            $valores = array_map(fn ($v) => is_string($v) ? $v : '', $post);
            return $id === null ? $this->adminPistas($e->errores, $valores) : $this->adminPista($id, $e->errores, $valores);
        }
        return $this->avisar('ok', $id === null ? 'Pista creada.' : 'Cambios guardados.', '/admin/pistas');
    }

    private function adminActivarPista(int $id, array $post): Respuesta
    {
        $this->exigirAdmin('/admin/pistas');
        $activa = self::texto($post, 'activa') === '1';
        try {
            $this->pistas->cambiarActiva($id, $activa, $this->ahora);
        } catch (ErrorReserva $e) {
            return $this->avisar('error', $e->getMessage(), '/admin/pistas');
        }
        return $this->avisar('ok', $activa ? 'Pista activada: ya se puede reservar.' : 'Pista desactivada: ya no aparece en la agenda.', '/admin/pistas');
    }

    private function adminCierres(array $errores = [], array $valores = []): Respuesta
    {
        $this->exigirAdmin('/admin/cierres');
        $valores += ['fecha' => $this->ahora->format('Y-m-d')];
        return $this->pagina('admin-cierres', 'Cierres', [
            'cierres' => $this->cierres->proximos($this->ahora), 'pistas' => $this->pistas->todas(),
            'errores' => $errores, 'valores' => $valores,
        ], $errores ? 422 : 200);
    }

    private function adminCrearCierre(array $post): Respuesta
    {
        $admin = $this->exigirAdmin('/admin/cierres');
        try {
            $hecho = $this->cierres->crear($post, self::texto($post, 'cancelar') === '1', $admin['id'], $this->ahora);
        } catch (ErrorValidacion $e) {
            return $this->adminCierres($e->errores, array_map(fn ($v) => is_string($v) ? $v : '', $post));
        } catch (ErrorReserva $e) {
            return $this->adminCierres(['afectadas' => $e->getMessage()], array_map(fn ($v) => is_string($v) ? $v : '', $post));
        }
        $extra = $hecho['canceladas'] > 0 ? " Se han cancelado {$hecho['canceladas']} reservas." : '';
        return $this->avisar('ok', 'Cierre creado.' . $extra, '/admin/cierres');
    }

    private function adminBorrarCierre(int $id): Respuesta
    {
        $this->exigirAdmin('/admin/cierres');
        $this->cierres->borrar($id);
        return $this->avisar('ok', 'Cierre quitado: esas horas vuelven a estar libres.', '/admin/cierres');
    }

    private function adminFijas(array $errores = [], array $valores = [], ?array $plan = null): Respuesta
    {
        $this->exigirAdmin('/admin/fijas');
        $hoy = $this->ahora->format('Y-m-d');
        $valores += ['desde' => $hoy, 'hasta' => Hora::sumarDias($hoy, 90), 'inicio' => '18:00', 'fin' => '19:00'];
        return $this->pagina('admin-fijas', 'Reservas fijas', [
            'fijas' => $this->fijas->lista($this->ahora), 'pistas' => $this->pistas->activas(),
            'errores' => $errores, 'valores' => $valores, 'plan' => $plan,
        ], $errores ? 422 : 200);
    }

    /** Sin "confirmar" enseña la vista previa con los conflictos; con "confirmar", la crea. */
    private function adminCrearFija(array $post): Respuesta
    {
        $admin = $this->exigirAdmin('/admin/fijas');
        $valores = array_map(fn ($v) => is_string($v) ? $v : '', $post);
        try {
            if (self::texto($post, 'confirmar') !== '1') {
                return $this->adminFijas([], $valores, $this->fijas->planificar($post, $this->ahora));
            }
            $hecho = $this->fijas->crear($post, $admin['id'], $this->ahora);
        } catch (ErrorValidacion $e) {
            return $this->adminFijas($e->errores, $valores);
        }
        $saltados = count($hecho['conflictos']);
        $texto = "Reserva fija creada: {$hecho['creadas']} días reservados." . ($saltados > 0 ? " $saltados días se han saltado por conflictos." : '');
        return $this->avisar('ok', $texto, '/admin/fijas');
    }

    private function adminAnularFija(int $id): Respuesta
    {
        $admin = $this->exigirAdmin('/admin/fijas');
        try {
            $n = $this->fijas->anular($id, $admin['id'], $this->ahora);
        } catch (ErrorReserva $e) {
            return $this->avisar('error', $e->getMessage(), '/admin/fijas');
        }
        return $this->avisar('ok', "Reserva fija anulada. Se han liberado $n días.", '/admin/fijas');
    }

    // ---------- Cuentas ----------

    private function formularioAcceso(string $vista, array $get, array $errores = [], array $valores = []): Respuesta
    {
        $volver = self::rutaSegura(self::texto($get, 'volver'));
        if ($this->usuario !== null) {
            return Respuesta::redirigir($volver);
        }
        $titulo = $vista === 'registro' ? 'Crear cuenta' : 'Entrar';
        return $this->pagina($vista, $titulo, compact('volver', 'errores', 'valores'), $errores ? 422 : 200);
    }

    private function registrar(array $post): Respuesta
    {
        $valores = ['nombre' => self::texto($post, 'nombre'), 'email' => self::texto($post, 'email')];
        try {
            $id = $this->usuarios->registrar($valores['nombre'], $valores['email'], self::texto($post, 'clave'), $this->ahora);
        } catch (ErrorValidacion $e) {
            return $this->formularioAcceso('registro', $post, $e->errores, $valores);
        }
        $this->iniciarSesion($id);
        return $this->avisar('ok', 'Cuenta creada. Ya puedes reservar.', self::rutaSegura(self::texto($post, 'volver')));
    }

    private function entrar(array $post): Respuesta
    {
        $email = self::texto($post, 'email');
        try {
            $usuario = $this->usuarios->entrar($email, self::texto($post, 'clave'), $this->ahora);
        } catch (ErrorValidacion $e) {
            return $this->formularioAcceso('entrar', $post, $e->errores, ['email' => $email]);
        }
        $this->iniciarSesion($usuario['id']);
        return Respuesta::redirigir(self::rutaSegura(self::texto($post, 'volver')));
    }

    private function salir(): Respuesta
    {
        $_SESSION = [];
        self::renovarIdSesion();
        return Respuesta::redirigir('/');
    }

    private function iniciarSesion(int $id): void
    {
        // Id de sesión nuevo al entrar: evita la "fijación de sesión" (que alguien te
        // haga usar un id que él ya conoce)
        self::renovarIdSesion();
        $_SESSION = ['usuario_id' => $id];
    }

    private static function renovarIdSesion(): void
    {
        if (session_status() === PHP_SESSION_ACTIVE) {
            session_regenerate_id(true);
        }
    }

    private function exigirSesion(string $volver): array
    {
        return $this->usuario ?? throw new SesionNecesaria($volver);
    }

    /** Sin sesión, a entrar; con sesión de socio, 403. El rol se lee de la base de datos en cada petición. */
    private function exigirAdmin(string $volver): array
    {
        $usuario = $this->exigirSesion($volver);
        if (!Usuarios::esAdmin($usuario)) {
            throw new ErrorHttp(403, 'Esta parte es solo para la administración del polideportivo.');
        }
        return $usuario;
    }

    // ---------- Ayudas ----------

    private function pagina(string $vista, string $titulo, array $datos, int $estado = 200): Respuesta
    {
        $aviso = $_SESSION['aviso'] ?? null;
        unset($_SESSION['aviso']); // los avisos se enseñan una sola vez
        $comunes = ['titulo' => $titulo, 'usuario' => $this->usuario, 'aviso' => $aviso];
        return new Respuesta($this->vista->pintar($vista, $datos + $comunes), $estado);
    }

    private function avisar(string $tipo, string $texto, string $ruta): Respuesta
    {
        $_SESSION['aviso'] = compact('tipo', 'texto');
        return Respuesta::redirigir($ruta);
    }

    private static function enlaceDia(string $fecha): string
    {
        return Hora::fechaValida($fecha) ? '/?fecha=' . $fecha : '/';
    }

    /** Lee un campo como texto: si llega un array (?fecha[]=x) o no llega, devuelve ''. */
    private static function texto(array $datos, string $clave): string
    {
        return is_string($datos[$clave] ?? null) ? $datos[$clave] : '';
    }

    /** Solo rutas internas: "//malo.com" o "https://malo.com" mandarían al usuario a otra web. */
    private static function rutaSegura(string $ruta): string
    {
        return preg_match('#^/(?![/\\\\])[^\x00-\x1f\\\\]*$#D', $ruta) ? $ruta : '/';
    }
}
