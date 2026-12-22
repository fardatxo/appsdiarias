<?php
use Reservas\Fijas;
use Reservas\Hora;
use Reservas\Vista;

$actual = 'fijas';
?>
<h1>Reservas fijas</h1>
<?php require __DIR__ . '/admin-menu.php'; ?>
<p>Una reserva que se repite cada semana (una escuela, un club). Se reservan todos los días libres de golpe.</p>

<?php if ($plan): ?>
  <section class="ficha previa" aria-labelledby="titulo-previa">
    <h2 id="titulo-previa">Vista previa: «<?= Vista::e($plan['datos']['nombre']) ?>»</h2>
    <p><?= Vista::e($plan['pista']['nombre']) ?>, los <?= Fijas::DIAS[$plan['datos']['dia_semana']] ?>
      de <?= Hora::texto($plan['datos']['inicio']) ?> a <?= Hora::texto($plan['datos']['fin']) ?>.</p>
    <p><b><?= count($plan['libres']) ?> días libres</b> se reservarán.</p>
    <?php if ($plan['conflictos']): ?>
      <p><b><?= count($plan['conflictos']) ?> días con conflicto</b> se saltarán:</p>
      <ul class="conflictos">
        <?php foreach ($plan['conflictos'] as $c): ?>
          <li><?= Vista::e(Hora::fechaLarga($c['fecha'])) ?>: <?= Vista::e($c['motivo']) ?></li>
        <?php endforeach ?>
      </ul>
    <?php endif ?>
    <?php if ($plan['libres']): ?>
      <form method="post" action="/admin/fijas">
        <?= Vista::csrf() ?>
        <?php foreach (['nombre', 'pista', 'dia_semana', 'inicio', 'fin', 'desde', 'hasta'] as $clave): ?>
          <input type="hidden" name="<?= $clave ?>" value="<?= Vista::e($valores[$clave] ?? '') ?>">
        <?php endforeach ?>
        <input type="hidden" name="confirmar" value="1">
        <button>Confirmar y reservar <?= count($plan['libres']) ?> días</button>
      </form>
    <?php else: ?>
      <p>No hay ningún día libre: cambia las fechas o la hora.</p>
    <?php endif ?>
  </section>
<?php endif ?>

<?php if ($fijas): ?>
<ul class="lista">
  <?php foreach ($fijas as $f): ?>
    <li<?= $f['activa'] ? '' : ' class="historial"' ?>>
      <div>
        <b><?= Vista::e($f['nombre']) ?></b>
        <span><?= Vista::e($f['pista']) ?>, los <?= Fijas::DIAS[$f['dia_semana']] ?> de <?= Hora::texto($f['inicio']) ?> a <?= Hora::texto($f['fin']) ?></span>
        <small>Del <?= Vista::e(Hora::fechaLarga($f['desde'])) ?> al <?= Vista::e(Hora::fechaLarga($f['hasta'])) ?> · <?= $f['pendientes'] ?> días por jugar</small>
      </div>
      <?php if ($f['activa']): ?>
        <form method="post" action="/admin/fijas/<?= $f['id'] ?>/anular"><?= Vista::csrf() ?><button class="suave">Anular</button></form>
      <?php else: ?>
        <small>Anulada</small>
      <?php endif ?>
    </li>
  <?php endforeach ?>
</ul>
<?php endif ?>

<h2>Nueva reserva fija</h2>
<form class="ficha" method="post" action="/admin/fijas">
  <?= Vista::csrf() ?>
  <?php $campo = ['nombre', 'Nombre (se verá en la agenda)', 'text', 'off']; require __DIR__ . '/campo.php'; ?>
  <label class="campo">
    <span>Pista</span>
    <select name="pista" required>
      <?php foreach ($pistas as $p): ?>
        <option value="<?= $p['id'] ?>"<?= ($valores['pista'] ?? '') === (string) $p['id'] ? ' selected' : '' ?>><?= Vista::e($p['nombre']) ?> (<?= Hora::texto($p['apertura']) ?>–<?= Hora::texto($p['cierre']) ?>)</option>
      <?php endforeach ?>
    </select>
    <?php if (isset($errores['pista'])): ?><small class="error"><?= Vista::e($errores['pista']) ?></small><?php endif ?>
  </label>
  <label class="campo">
    <span>Cada</span>
    <select name="dia_semana" required>
      <?php foreach (Fijas::DIAS as $n => $dia): ?>
        <option value="<?= $n ?>"<?= ($valores['dia_semana'] ?? '') === (string) $n ? ' selected' : '' ?>><?= $dia ?></option>
      <?php endforeach ?>
    </select>
    <?php if (isset($errores['dia_semana'])): ?><small class="error"><?= Vista::e($errores['dia_semana']) ?></small><?php endif ?>
  </label>
  <?php
  foreach ([['inicio', 'De', 'time', 'off'], ['fin', 'A', 'time', 'off'], ['desde', 'Primer día', 'date', 'off'], ['hasta', 'Último día', 'date', 'off']] as $campo) {
      require __DIR__ . '/campo.php';
  }
  ?>
  <button>Ver los días y los conflictos</button>
</form>
