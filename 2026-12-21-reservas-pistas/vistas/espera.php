<?php
use Reservas\Hora;
use Reservas\ListaEspera;
use Reservas\Vista;
?>
<h1>Lista de espera</h1>
<form class="ficha" method="post" action="/esperas">
  <?= Vista::csrf() ?>
  <input type="hidden" name="pista" value="<?= $pista['id'] ?>">
  <input type="hidden" name="fecha" value="<?= Vista::e($fecha) ?>">
  <input type="hidden" name="inicio" value="<?= Hora::texto($inicio) ?>">
  <p class="destacado"><?= Vista::e($pista['nombre']) ?><br><?= Vista::e(ucfirst(Hora::fechaLarga($fecha))) ?></p>
  <p>Este hueco está ocupado. Si quien lo tiene cancela, <b>te lo reservamos automáticamente</b>
    (por orden de llegada) y lo verás en «Mis reservas».</p>
  <fieldset>
    <legend>¿Cuánto tiempo quieres jugar?</legend>
    <?php foreach ($opciones as $n): ?>
      <label class="opcion">
        <input type="radio" name="turnos" value="<?= $n ?>"<?= $n === 1 ? ' checked' : '' ?>>
        <span><?= Hora::texto($inicio) ?>–<?= Hora::texto($inicio + $n * $pista['turno']) ?></span>
        <b><?= Vista::euros($n * $pista['precio']) ?></b>
      </label>
    <?php endforeach ?>
  </fieldset>
  <p class="nota">Puedes estar en <?= ListaEspera::MAX_ESPERAS ?> listas a la vez. Si el hueco se libera
    cuando faltan menos de 2 horas, no se reserva solo: queda libre para quien llegue antes.</p>
  <button>Apuntarme</button>
  <a href="/?fecha=<?= Vista::e($fecha) ?>">Volver a la agenda</a>
</form>
