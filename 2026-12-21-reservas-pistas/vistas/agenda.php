<?php
use Reservas\Hora;
use Reservas\Vista;

// Enlace a la agenda conservando el otro filtro
$enlace = fn (string $f, string $d): string => Vista::e('/?' . http_build_query(array_filter(['fecha' => $f, 'deporte' => $d])));
$etiquetas = ['mia' => 'Tu reserva', 'ocupada' => 'Ocupada', 'pasada' => '', 'cerrada' => ''];
// Texto de cada celda que no es un hueco libre. El nombre del socio solo lo ve la administración.
$textoCelda = function (array $tramo) use ($etiquetas, $verNombres): string {
    return match ($tramo['estado']) {
        'bloqueada' => 'Cerrada: ' . $tramo['reserva']['motivo_cierre'],
        'fija' => $tramo['reserva']['fija'],
        'ocupada', 'mia' => $verNombres ? $tramo['reserva']['socio'] : $etiquetas[$tramo['estado']],
        default => $etiquetas[$tramo['estado']],
    };
};
?>
<h1><?= Vista::e(ucfirst(Hora::fechaLarga($fecha))) ?></h1>

<nav class="dias" aria-label="Día">
  <?php foreach ($dias as $dia): [$nombre, $numero] = Hora::fechaCorta($dia); ?>
    <a href="<?= $enlace($dia, $deporte) ?>"<?= $dia === $fecha ? ' aria-current="date"' : '' ?>><?= Vista::e($nombre) ?> <b><?= $numero ?></b></a>
  <?php endforeach ?>
</nav>

<nav class="deportes" aria-label="Deporte">
  <?php foreach (['' => 'Todos'] + array_combine($deportes, $deportes) as $valor => $texto): ?>
    <a href="<?= $enlace($fecha, (string) $valor) ?>"<?= $valor === $deporte ? ' aria-current="true"' : '' ?>><?= Vista::e($texto) ?></a>
  <?php endforeach ?>
</nav>

<p class="resumen">
  <?= match ($cuadricula['libres']) { 0 => 'No quedan turnos libres este día.', 1 => 'Queda 1 turno libre.', default => "Quedan {$cuadricula['libres']} turnos libres. Elige uno para reservarlo." } ?>
</p>

<div class="desplaza" tabindex="0" role="region" aria-label="Horario de las pistas">
<table class="agenda<?= count($pistas) <= 2 ? ' pocas' : '' ?>">
  <thead>
    <tr>
      <th scope="col">Hora</th>
      <?php foreach ($pistas as $p): ?>
        <th scope="col"><?= Vista::e($p['nombre']) ?><small><?= $p['turno'] ?> min · <?= Vista::euros($p['precio']) ?></small></th>
      <?php endforeach ?>
    </tr>
  </thead>
  <tbody>
    <?php foreach ($cuadricula['filas'] as $minuto): ?>
      <tr<?= $minuto % 60 === 0 ? ' class="en-punto"' : '' ?>>
        <th scope="row"><?= $minuto % 60 === 0 ? Hora::texto($minuto) : '<span class="oculto">' . Hora::texto($minuto) . '</span>' ?></th>
        <?php foreach ($pistas as $p): ?>
          <?php if ($tramo = $cuadricula['celdas'][$minuto][$p['id']] ?? null): ?>
            <td rowspan="<?= $tramo['filas'] ?>" class="<?= $tramo['estado'] ?>">
              <?php $horas = Hora::texto($tramo['inicio']) . '–' . Hora::texto($tramo['fin']); ?>
              <?php if ($tramo['estado'] === 'libre'): ?>
                <a href="<?= Vista::e('/reservar?' . http_build_query(['pista' => $p['id'], 'fecha' => $fecha, 'inicio' => Hora::texto($tramo['inicio'])])) ?>"
                   aria-label="Reservar <?= Vista::e($p['nombre']) ?>, <?= $horas ?>"><?= $horas ?></a>
              <?php elseif ($tramo['estado'] === 'ocupada' && Hora::momento($fecha, $tramo['inicio']) > $ahora): ?>
                <?php // Un hueco ajeno que aún no ha empezado: se puede esperar a que se libere ?>
                <div><?= Vista::e($textoCelda($tramo)) ?><small><?= $horas ?></small>
                  <a class="apuntarse" href="<?= Vista::e('/espera?' . http_build_query(['pista' => $p['id'], 'fecha' => $fecha, 'inicio' => Hora::texto($tramo['inicio'])])) ?>"
                     aria-label="Lista de espera de <?= Vista::e($p['nombre']) ?>, <?= $horas ?>">Lista de espera</a></div>
              <?php elseif (($texto = $textoCelda($tramo)) !== ''): ?>
                <div><?= Vista::e($texto) ?><small><?= $horas ?></small></div>
              <?php endif ?>
            </td>
          <?php endif ?>
        <?php endforeach ?>
      </tr>
    <?php endforeach ?>
  </tbody>
</table>
</div>
<ul class="leyenda">
  <li class="libre">Libre</li><li class="mia">Tu reserva</li><li class="ocupada">Ocupada</li><li class="fija">Reserva fija</li><li class="bloqueada">Cierre</li><li class="cerrada">Cerrada o ya pasada</li>
</ul>
