<?php
use Reservas\Hora;
use Reservas\ListaEspera;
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
        <small><?= Vista::euros($r['precio']) ?><?= $r['de_espera'] ? ' · conseguida en la lista de espera' : '' ?></small>
      </div>
      <div class="acciones">
        <a href="/reservas/<?= $r['id'] ?>/calendario.ics" download>Añadir al calendario</a>
        <?php if (Reservas::sePuedeCancelar($r, $ahora)): ?>
          <form method="post" action="/reservas/<?= $r['id'] ?>/cancelar"><?= Vista::csrf() ?><button class="suave">Cancelar reserva</button></form>
        <?php else: ?>
          <small>Ya no se puede cancelar</small>
        <?php endif ?>
      </div>
    </li>
  <?php endforeach ?>
</ul>
<?php if ($esperas): ?>
  <h2>En lista de espera (<?= count($esperas) ?> de <?= ListaEspera::MAX_ESPERAS ?>)</h2>
  <ul class="lista">
    <?php foreach ($esperas as $e): ?>
      <li>
        <div>
          <b><?= Vista::e($e['pista']) ?></b>
          <span><?= Vista::e(Hora::fechaLarga($e['fecha'])) ?>, <?= Hora::texto($e['inicio']) ?>–<?= Hora::texto($e['fin']) ?></span>
          <small><?= $e['puesto'] === 1 ? 'Eres el primero de la lista' : "Puesto {$e['puesto']} en la lista" ?></small>
        </div>
        <form method="post" action="/esperas/<?= $e['id'] ?>/retirar"><?= Vista::csrf() ?><button class="suave">Salir de la lista</button></form>
      </li>
    <?php endforeach ?>
  </ul>
<?php endif ?>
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
