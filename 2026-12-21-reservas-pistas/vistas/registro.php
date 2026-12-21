<?php use Reservas\Vista; ?>
<h1>Crear cuenta</h1>
<form class="ficha" method="post" action="/registro">
  <?= Vista::csrf() ?>
  <input type="hidden" name="volver" value="<?= Vista::e($volver) ?>">
  <?php $campo = ['nombre', 'Nombre', 'text', 'name']; require __DIR__ . '/campo.php'; ?>
  <?php $campo = ['email', 'Correo', 'email', 'username']; require __DIR__ . '/campo.php'; ?>
  <?php $campo = ['clave', 'Contraseña (mínimo 8 caracteres)', 'password', 'new-password']; require __DIR__ . '/campo.php'; ?>
  <button>Crear cuenta</button>
  <a href="/entrar?volver=<?= rawurlencode($volver) ?>">Ya tengo cuenta</a>
</form>
