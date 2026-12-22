<?php
use Reservas\Hora;
use Reservas\Reservas;
use Reservas\Vista;
?>
<h1>Mis reservas</h1>
<h2>Pendientes (<?= count($pendientes) ?> de <?= Reservas::MAX_PENDIENTES ?>)</h2>
<?php if (!$pendientes): ?>
  <p>No tienes ninguna. <a href="/">Mira qué pistas están libres.</a></p>
<?php endif ?>
<ul class="lista">
  <?php foreach ($pendientes as $r): ?>
    <li>
      <div>
        <b><?= Vista::e($r['pista']) ?></b>
        <span><?= Vista::e(Hora::fechaLarga($r['fecha'])) ?>, <?= Hora::texto($r['inicio']) ?>–<?= Hora::texto($r['fin']) ?></span>
        <small><?= Vista::euros($r['precio']) ?></small>
      </div>
      <?php if (Reservas::sePuedeCancelar($r, $ahora)): ?>
        <form method="post" action="/reservas/<?= $r['id'] ?>/cancelar"><?= Vista::csrf() ?><button class="suave">Cancelar reserva</button></form>
      <?php else: ?>
        <small>Ya no se puede cancelar</small>
      <?php endif ?>
    </li>
  <?php endforeach ?>
</ul>
<?php if ($historial): ?>
  <h2>Historial</h2>
  <ul class="lista historial">
    <?php foreach ($historial as $r): ?>
      <li>
        <div>
          <b><?= Vista::e($r['pista']) ?></b>
          <span><?= Vista::e(Hora::fechaLarga($r['fecha'])) ?>, <?= Hora::texto($r['inicio']) ?>–<?= Hora::texto($r['fin']) ?></span>
        </div>
        <small><?= match (true) {
          $r['cancelada_por'] !== null => 'Cancelada por el polideportivo: ' . Vista::e($r['motivo']),
          $r['estado'] === 'cancelada' => 'Cancelada',
          default => 'Jugada',
        } ?></small>
      </li>
    <?php endforeach ?>
  </ul>
<?php endif ?>
