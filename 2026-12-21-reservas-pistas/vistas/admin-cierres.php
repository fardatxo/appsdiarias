<?php
use Reservas\Hora;
use Reservas\Vista;

$actual = 'cierres';
?>
<h1>Cierres</h1>
<?php require __DIR__ . '/admin-menu.php'; ?>
<p>Horas en las que no se puede reservar: mantenimiento, festivos, torneos... Los socios ven el motivo en la agenda.</p>

<?php if ($cierres): ?>
<ul class="lista">
  <?php foreach ($cierres as $c): ?>
    <li>
      <div>
        <b><?= Vista::e($c['pista'] ?? 'Todo el polideportivo') ?></b>
        <span><?= Vista::e(ucfirst(Hora::fechaLarga($c['fecha']))) ?>,
          <?= $c['inicio'] === 0 && $c['fin'] === 1440 ? 'todo el día' : Hora::texto($c['inicio']) . '–' . Hora::texto($c['fin']) ?></span>
        <small><?= Vista::e($c['motivo']) ?></small>
      </div>
      <form method="post" action="/admin/cierres/<?= $c['id'] ?>/borrar"><?= Vista::csrf() ?><button class="suave">Quitar</button></form>
    </li>
  <?php endforeach ?>
</ul>
<?php else: ?>
  <p><small>No hay cierres previstos.</small></p>
<?php endif ?>

<h2>Nuevo cierre</h2>
<form class="ficha" method="post" action="/admin/cierres">
  <?= Vista::csrf() ?>
  <?php if (isset($errores['afectadas'])): ?><p class="aviso error" role="alert"><?= Vista::e($errores['afectadas']) ?></p><?php endif ?>
  <label class="campo">
    <span>Pista</span>
    <select name="pista">
      <option value="">Todo el polideportivo</option>
      <?php foreach ($pistas as $p): ?>
        <option value="<?= $p['id'] ?>"<?= ($valores['pista'] ?? '') === (string) $p['id'] ? ' selected' : '' ?>><?= Vista::e($p['nombre']) ?></option>
      <?php endforeach ?>
    </select>
    <?php if (isset($errores['pista'])): ?><small class="error"><?= Vista::e($errores['pista']) ?></small><?php endif ?>
  </label>
  <?php
  foreach ([['fecha', 'Día', 'date', 'off'], ['inicio', 'Desde (vacío = todo el día)', 'time', 'off', false],
            ['fin', 'Hasta (vacío = todo el día)', 'time', 'off', false], ['motivo', 'Motivo (lo verán los socios)', 'text', 'off']] as $campo) {
      require __DIR__ . '/campo.php';
  }
  ?>
  <label class="opcion"><input type="checkbox" name="cancelar" value="1"<?= ($valores['cancelar'] ?? '') === '1' ? ' checked' : '' ?>> Cancelar las reservas afectadas</label>
  <button>Crear cierre</button>
</form>
