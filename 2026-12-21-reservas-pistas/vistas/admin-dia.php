<?php
use Reservas\Hora;
use Reservas\Vista;

$actual = 'dia';
$activas = array_filter($reservas, fn (array $r): bool => $r['estado'] === 'activa');
$total = array_sum(array_column($activas, 'precio'));
?>
<h1>Administración</h1>
<?php require __DIR__ . '/admin-menu.php'; ?>

<form class="en-linea" method="get" action="/admin">
  <a href="/admin?fecha=<?= Hora::sumarDias($fecha, -1) ?>" aria-label="Día anterior">←</a>
  <label>Día <input type="date" name="fecha" value="<?= Vista::e($fecha) ?>"></label>
  <button class="suave-verde">Ver</button>
  <a href="/admin?fecha=<?= Hora::sumarDias($fecha, 1) ?>" aria-label="Día siguiente">→</a>
</form>

<h2><?= Vista::e(ucfirst(Hora::fechaLarga($fecha))) ?>: <?= count($activas) ?> reservas · <?= Vista::euros($total) ?></h2>
<?php if (!$reservas): ?>
  <p>No hay reservas este día. <a href="/?fecha=<?= Vista::e($fecha) ?>">Ver la agenda</a></p>
<?php else: ?>
<div class="desplaza">
<table class="tabla">
  <thead><tr><th>Hora</th><th>Pista</th><th>Quién</th><th>Precio</th><th>Estado</th></tr></thead>
  <tbody>
  <?php foreach ($reservas as $r): ?>
    <tr<?= $r['estado'] === 'cancelada' ? ' class="tachada"' : '' ?>>
      <td><?= Hora::texto($r['inicio']) ?>–<?= Hora::texto($r['fin']) ?></td>
      <td><?= Vista::e($r['pista']) ?></td>
      <td>
        <?php if ($r['fija'] !== null): ?>
          <b><?= Vista::e($r['fija']) ?></b><small>reserva fija</small>
        <?php else: ?>
          <?= Vista::e($r['socio']) ?><small><?= Vista::e($r['email']) ?></small>
        <?php endif ?>
      </td>
      <td><?= Vista::euros($r['precio']) ?></td>
      <td>
        <?php if ($r['estado'] === 'cancelada'): ?>
          Cancelada<?= $r['motivo'] !== null ? '<small>' . Vista::e($r['motivo']) . '</small>' : '' ?>
        <?php elseif (Hora::momento($r['fecha'], $r['inicio']) <= $ahora): ?>
          Jugada o en juego
        <?php else: ?>
          <form class="cancelar-admin" method="post" action="/admin/reservas/<?= $r['id'] ?>/cancelar">
            <?= Vista::csrf() ?>
            <input type="hidden" name="fecha" value="<?= Vista::e($fecha) ?>">
            <input name="motivo" required minlength="3" maxlength="120" placeholder="Motivo" aria-label="Motivo para cancelar la reserva de las <?= Hora::texto($r['inicio']) ?> en <?= Vista::e($r['pista']) ?>">
            <button class="suave">Cancelar</button>
          </form>
        <?php endif ?>
      </td>
    </tr>
  <?php endforeach ?>
  </tbody>
</table>
</div>
<?php endif ?>
