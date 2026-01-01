// main.js: dynamic professor counter fetch
async function fetchProfCount() {
  try {
    const res = await fetch('/api/prof_count');
    const data = await res.json();
    const el = document.getElementById('profCount');
    if (el) {
      const target = data.professor_count || 0;
      let current = parseInt(el.textContent.replace(/,/g,'')) || 0;
      const step = Math.max(1, Math.floor((target - current)/30) || 1);
      const iv = setInterval(() => {
        if (current < target) {
          current += step;
          el.textContent = current.toLocaleString();
        } else {
          el.textContent = target.toLocaleString();
          clearInterval(iv);
        }
      }, 40);
    }
  } catch (err) {
    console.error('Failed fetch prof count', err);
  }
}

document.addEventListener('DOMContentLoaded', () => {
  fetchProfCount();
});
