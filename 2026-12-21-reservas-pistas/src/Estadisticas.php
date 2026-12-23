<?php
declare(strict_types=1);

namespace Reservas;

use DateTimeImmutable;
use PDO;

/**
 * Ocupación e ingresos de un periodo, por pista, por hora del día y por día de la semana.
 *
 * Ocupación = minutos reservados / minutos que la pista estaba abierta (su horario menos
 * los cierres). Se cuenta en minutos y no en turnos porque cada pista tiene su duración.
 */
final class Estadisticas
{
    /** Periodo máximo, para que una petición no recorra años de datos */
    public const MAX_DIAS = 92;
    public const DIAS_SEMANA = [1 => 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'];

    public function __construct(private PDO $pdo, private Pistas $pistas, private Cierres $cierres)
    {
    }

    /** Lee desde/hasta de un formulario. Por defecto: los últimos 30 días y lo que se puede reservar. */
    public static function periodo(string $desde, string $hasta, DateTimeImmutable $ahora): array
    {
        $hoy = $ahora->format('Y-m-d');
        $desde = Hora::fechaValida($desde) ? $desde : Hora::sumarDias($hoy, -30);
        $hasta = Hora::fechaValida($hasta) ? $hasta : Hora::sumarDias($hoy, Reservas::DIAS_ANTELACION);
        if ($desde > $hasta) {
            [$desde, $hasta] = [$hasta, $desde];
        }
        if (self::dias($desde, $hasta) > self::MAX_DIAS) {
            $hasta = Hora::sumarDias($desde, self::MAX_DIAS - 1);
        }
        return [$desde, $hasta];
    }

    public static function dias(string $desde, string $hasta): int
    {
        return (new DateTimeImmutable($desde))->diff(new DateTimeImmutable($hasta))->days + 1;
    }

    /**
     * @return array{pistas: list<array>, horas: array<int, array>, semana: array<int, array>, total: array}
     */
    public function calcular(string $desde, string $hasta): array
    {
        $vacio = fn (): array => ['abiertos' => 0, 'reservados' => 0, 'ingresos' => 0.0, 'reservas' => 0];
        $pistas = $this->pistas->activas();
        $porPista = [];
        foreach ($this->pistas->todas() as $p) {
            $porPista[$p['id']] = ['id' => $p['id'], 'nombre' => $p['nombre'], 'deporte' => $p['deporte'], 'activa' => (bool) $p['activa'], 'canceladas' => 0] + $vacio();
        }
        $horas = array_fill(0, 24, $vacio());                                // 0 a 23 h
        $semana = array_fill_keys(array_keys(self::DIAS_SEMANA), $vacio());   // 1 (lunes) a 7

        // 1) Minutos abiertos: horario de cada pista activa, día a día, quitando los cierres
        for ($fecha = $desde; $fecha <= $hasta; $fecha = Hora::sumarDias($fecha, 1)) {
            $diaSemana = (int) (new DateTimeImmutable($fecha))->format('N');
            $cierres = $this->cierres->delDia($fecha, $pistas);
            foreach ($pistas as $p) {
                foreach (self::restar([$p['apertura'], $p['cierre']], $cierres[$p['id']] ?? []) as [$ini, $fin]) {
                    $porPista[$p['id']]['abiertos'] += $fin - $ini;
                    $semana[$diaSemana]['abiertos'] += $fin - $ini;
                    foreach (self::porHoras($ini, $fin) as $h => $minutos) {
                        $horas[$h]['abiertos'] += $minutos;
                    }
                }
            }
        }

        // 2) Reservas: las activas suman minutos e ingresos; las canceladas solo se cuentan
        $consulta = $this->pdo->prepare('SELECT * FROM reservas WHERE fecha BETWEEN ? AND ?');
        $consulta->execute([$desde, $hasta]);
        $total = $vacio() + ['canceladas' => 0];
        foreach ($consulta as $r) {
            if ($r['estado'] === 'cancelada') {
                $porPista[$r['pista_id']]['canceladas']++;
                $total['canceladas']++;
                continue;
            }
            $duracion = $r['fin'] - $r['inicio'];
            $diaSemana = (int) (new DateTimeImmutable($r['fecha']))->format('N');
            foreach ([&$porPista[$r['pista_id']], &$semana[$diaSemana], &$total] as &$grupo) {
                $grupo['reservados'] += $duracion;
                $grupo['ingresos'] += $r['precio'];
                $grupo['reservas']++;
            }
            unset($grupo);
            // Por horas, el precio se reparte según los minutos que caen en cada hora
            foreach (self::porHoras($r['inicio'], $r['fin']) as $h => $minutos) {
                $horas[$h]['reservados'] += $minutos;
                $horas[$h]['ingresos'] += $r['precio'] * $minutos / $duracion;
                $horas[$h]['reservas']++; // reservas que tocan esa hora
            }
        }
        $total['abiertos'] = array_sum(array_column($porPista, 'abiertos'));

        // Las pistas desactivadas solo salen si tuvieron reservas en el periodo
        $porPista = array_filter($porPista, fn (array $p): bool => $p['activa'] || $p['reservas'] + $p['canceladas'] > 0);
        // Las horas sin nada abierto ni reservado (de madrugada) no interesan
        $horas = array_filter($horas, fn (array $h): bool => $h['abiertos'] + $h['reservados'] > 0);

        $conOcupacion = fn (array $g): array => $g + ['ocupacion' => self::ocupacion($g['reservados'], $g['abiertos'])];
        return [
            'pistas' => array_values(array_map($conOcupacion, $porPista)),
            'horas' => array_map($conOcupacion, $horas),
            'semana' => array_map($conOcupacion, $semana),
            'total' => $conOcupacion($total) + ['de_espera' => $this->deEspera($desde, $hasta)],
        ];
    }

    /** Proporción de 0 a 1, o null si no había nada abierto (no se puede dividir entre 0). */
    public static function ocupacion(int $reservados, int $abiertos): ?float
    {
        return $abiertos > 0 ? min(1.0, $reservados / $abiertos) : null;
    }

    /**
     * Quita a un intervalo los tramos cerrados (ordenados y sin solaparse, como los da
     * Cierres::delDia). [540, 1350] menos [[600, 720]] → [[540, 600], [720, 1350]].
     *
     * @return list<array{int, int}>
     */
    public static function restar(array $intervalo, array $cierres): array
    {
        [$ini, $fin] = $intervalo;
        $trozos = [];
        foreach ($cierres as $c) {
            if ($c['inicio'] > $ini) {
                $trozos[] = [$ini, min($fin, $c['inicio'])];
            }
            $ini = max($ini, $c['fin']);
            if ($ini >= $fin) {
                break;
            }
        }
        if ($ini < $fin) {
            $trozos[] = [$ini, $fin];
        }
        return array_values(array_filter($trozos, fn (array $t): bool => $t[0] < $t[1]));
    }

    /**
     * Reparte un intervalo de minutos entre las horas del día que toca.
     * 570-690 (9:30-11:30) → [9 => 30, 10 => 60, 11 => 30]
     *
     * @return array<int, int>
     */
    public static function porHoras(int $inicio, int $fin): array
    {
        $reparto = [];
        for ($h = intdiv($inicio, 60); $h * 60 < $fin && $h < 24; $h++) {
            $reparto[$h] = min($fin, ($h + 1) * 60) - max($inicio, $h * 60);
        }
        return $reparto;
    }

    /** Cuántas reservas del periodo se consiguieron gracias a la lista de espera. */
    private function deEspera(string $desde, string $hasta): int
    {
        $consulta = $this->pdo->prepare(
            "SELECT COUNT(*) FROM esperas WHERE estado = 'asignada' AND fecha BETWEEN ? AND ?"
        );
        $consulta->execute([$desde, $hasta]);
        return (int) $consulta->fetchColumn();
    }
}
