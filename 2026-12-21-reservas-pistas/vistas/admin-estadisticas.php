<?php
use Reservas\Estadisticas;
use Reservas\Hora;
use Reservas\Vista;

$actual = 'estadisticas';
$t = $datos['total'];
$consulta = Vista::e(http_build_query(['desde' => $desde, 'hasta' => $hasta]));
// "62 %" y una barra <meter> (sin estilos en línea: la CSP no los permite)
$ocupacion = function (?float $o): string {
    if ($o === null) {
        return '<td>—</td>';
    }
    $texto = number_format($o * 100, 0, ',', '.') . "\u{A0}%";
    return '<td class="ocupacion"><meter min="0" max="1" low="0.4" high="0.8" optimum="1" value="' . round($o, 3) . '">'
        . $texto . '</meter> ' . $texto . '</td>';
};
$euros = fn (float $centimos): string => Vista::euros((int) round($centimos));
$horas = fn (int $minutos): string => number_format($minutos / 60, $minutos % 60 ? 1 : 0, ',', '.') . ' h';
?>
<h1>Estadísticas</h1>
<?php require __DIR__ . '/admin-menu.php'; ?>

<form class="en-linea" method="get" action="/admin/estadisticas">
  <label>Desde <input type="date" name="desde" value="<?= Vista::e($desde) ?>"></label>
  <label>Hasta <input type="date" name="hasta" value="<?= Vista::e($hasta) ?>"></label>
  <button class="suave-verde">Ver</button>
  <small>Máximo <?= Estadisticas::MAX_DIAS ?> días.</small>
</form>

<ul class="cifras">
  <li><b><?= $t['ocupacion'] === null ? '—' : number_format($t['ocupacion'] * 100, 0, ',', '.') . "\u{A0}%" ?></b> de ocupación</li>
  <li><b><?= $euros($t['ingresos']) ?></b> en reservas</li>
  <li><b><?= $t['reservas'] ?></b> reservas · <?= $t['canceladas'] ?> canceladas</li>
  <li><b><?= $t['de_espera'] ?></b> desde la lista de espera</li>
</ul>
<p class="descargas">
  Del <?= Vista::e(Hora::fechaLarga($desde)) ?> al <?= Vista::e(Hora::fechaLarga($hasta)) ?> ·
  Descargar CSV: <a href="/admin/estadisticas.csv?<?= $consulta ?>">por pista</a> ·
  <a href="/admin/reservas.csv?<?= $consulta ?>">todas las reservas</a>
</p>

<h2>Por pista</h2>
<div class="desplaza">
<table class="tabla">
  <thead><tr><th>Pista</th><th>Ocupación</th><th>Reservado / abierto</th><th>Reservas</th><th>Ingresos</th></tr></thead>
  <tbody>
  <?php foreach ($datos['pistas'] as $p): ?>
    <tr<?= $p['activa'] ? '' : ' class="tachada"' ?>>
      <td><?= Vista::e($p['nombre']) ?><small><?= Vista::e($p['deporte']) ?></small></td>
      <?= $ocupacion($p['ocupacion']) ?>
      <td><?= $horas($p['reservados']) ?> / <?= $horas($p['abiertos']) ?></td>
      <td><?= $p['reservas'] ?><?= $p['canceladas'] ? '<small>' . $p['canceladas'] . ' canceladas</small>' : '' ?></td>
      <td><?= $euros($p['ingresos']) ?></td>
    </tr>
  <?php endforeach ?>
  </tbody>
</table>
</div>

<h2>Por hora del día</h2>
<p><small>Qué franjas se llenan y cuáles se quedan vacías. Los ingresos de una reserva se reparten entre las horas que ocupa.</small></p>
<div class="desplaza">
<table class="tabla">
  <thead><tr><th>Franja</th><th>Ocupación</th><th>Reservado / abierto</th><th>Ingresos</th></tr></thead>
  <tbody>
  <?php foreach ($datos['horas'] as $h => $g): ?>
    <tr>
      <td><?= Hora::texto($h * 60) ?>–<?= Hora::texto(($h + 1) * 60) ?></td>
      <?= $ocupacion($g['ocupacion']) ?>
      <td><?= $horas($g['reservados']) ?> / <?= $horas($g['abiertos']) ?></td>
      <td><?= $euros($g['ingresos']) ?></td>
    </tr>
  <?php endforeach ?>
  </tbody>
</table>
</div>

<h2>Por día de la semana</h2>
<div class="desplaza">
<table class="tabla">
  <thead><tr><th>Día</th><th>Ocupación</th><th>Reservas</th><th>Ingresos</th></tr></thead>
  <tbody>
  <?php foreach ($datos['semana'] as $d => $g): ?>
    <tr>
      <td><?= Estadisticas::DIAS_SEMANA[$d] ?></td>
      <?= $ocupacion($g['ocupacion']) ?>
      <td><?= $g['reservas'] ?></td>
      <td><?= $euros($g['ingresos']) ?></td>
    </tr>
  <?php endforeach ?>
  </tbody>
</table>
</div>
