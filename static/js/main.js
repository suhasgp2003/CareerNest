// Replaces bootstrap.min.js for the two things the layout needs:
// the mobile menu ("collapse") and the Account dropdown.
//
// Usage: <button data-toggle="#some-id" aria-expanded="false">
// Clicking it adds/removes Tailwind's `hidden` class on #some-id.
// Elements marked data-dropdown also close when you click outside them or press Escape.

function closeDropdowns(except) {
  document.querySelectorAll('[data-dropdown]:not(.hidden)').forEach((menu) => {
    if (menu === except) return;
    menu.classList.add('hidden');
    const opener = document.querySelector(`[data-toggle="#${menu.id}"]`);
    if (opener) opener.setAttribute('aria-expanded', 'false');
  });
}

document.addEventListener('click', (event) => {
  const button = event.target.closest('[data-toggle]');
  const target = button ? document.querySelector(button.dataset.toggle) : null;

  // Clicking anywhere outside an open dropdown closes it.
  if (!event.target.closest('[data-dropdown]')) closeDropdowns(target);

  if (!target) return;
  const nowHidden = target.classList.toggle('hidden');
  button.setAttribute('aria-expanded', String(!nowHidden));
});

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') closeDropdowns(null);
});
