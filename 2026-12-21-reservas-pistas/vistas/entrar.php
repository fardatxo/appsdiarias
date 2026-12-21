<?php use Reservas\Vista; ?>
<h1>Entrar</h1>
<form class="ficha" method="post" action="/entrar">
  <?= Vista::csrf() ?>
  <input type="hidden" name="volver" value="<?= Vista::e($volver) ?>">
  <?php $campo = ['email', 'Correo', 'email', 'username']; require __DIR__ . '/campo.php'; ?>
  <?php $campo = ['clave', 'Contraseña', 'password', 'current-password']; require __DIR__ . '/campo.php'; ?>
  <button>Entrar</button>
  <a href="/registro?volver=<?= rawurlencode($volver) ?>">No tengo cuenta</a>
</form>
