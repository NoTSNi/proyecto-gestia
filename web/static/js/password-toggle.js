// GESTIA — toggle de visibilidad de contraseña (ojo) en todos los inputs type=password.
// Reutilizable: se ejecuta al cargar y tras cada swap de HTMX.
(function () {
  var ICON_EYE = '<svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M2.036 12.322a1.012 1.012 0 010-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178z"/><path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/></svg>';
  var ICON_EYE_OFF = '<svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M3.98 8.223A10.477 10.477 0 001.934 12C3.226 16.338 7.244 19.5 12 19.5c.993 0 1.953-.138 2.863-.395M6.228 6.228A10.451 10.451 0 0112 4.5c4.756 0 8.773 3.162 10.065 7.498a10.522 10.522 0 01-4.293 5.774M6.228 6.228L3 3m3.228 3.228l3.65 3.65m7.894 7.894L21 21m-3.228-3.228l-3.65-3.65m0 0a3 3 0 10-4.243-4.243m4.242 4.242L9.88 9.88"/></svg>';

  function enhance(root) {
    var scope = root || document;
    var inputs = scope.querySelectorAll('input[type="password"], input[type="text"][data-gestia-password]');
    inputs.forEach(function (input) {
      // Skip if already enhanced
      if (input.dataset.gestiaPwEnhanced) return;
      var parent = input.parentElement;
      if (!parent || getComputedStyle(parent).position === 'static') {
        // Create a wrapper only if not already positioned
        var wrapper = document.createElement('div');
        wrapper.style.position = 'relative';
        wrapper.style.width = '100%';
        parent.insertBefore(wrapper, input);
        wrapper.appendChild(input);
        parent = wrapper;
      } else {
        parent = parent; // already relative
      }
      input.dataset.gestiaPwEnhanced = '1';
      // Add right padding so text doesn't collide with the button
      input.style.paddingRight = '2.75rem';

      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'gestia-pw-toggle absolute inset-y-0 right-0 flex items-center pr-3 text-text-tertiary hover:text-text-primary transition-colors focus:outline-none';
      btn.setAttribute('aria-label', 'Mostrar contraseña');
      btn.setAttribute('aria-pressed', 'false');
      btn.innerHTML = ICON_EYE;
      // Ensure the parent is relatively positioned for the absolute button
      if (getComputedStyle(parent).position === 'static') parent.style.position = 'relative';
      parent.appendChild(btn);

      btn.addEventListener('click', function () {
        var isPw = input.type === 'password';
        input.type = isPw ? 'text' : 'password';
        btn.innerHTML = isPw ? ICON_EYE_OFF : ICON_EYE;
        btn.setAttribute('aria-label', isPw ? 'Ocultar contraseña' : 'Mostrar contraseña');
        btn.setAttribute('aria-pressed', isPw ? 'true' : 'false');
        // Keep focus on input for usability
        input.focus();
      });
    });
  }

  // Run on DOM ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { enhance(); });
  } else {
    enhance();
  }
  // Re-run after HTMX swaps (e.g. forms loaded dynamically)
  document.body.addEventListener('htmx:afterSwap', function (e) {
    if (e.detail && e.detail.target) enhance(e.detail.target);
  });
})();