'use strict';
const one = selector => document.querySelector(selector);
const all = selector => document.querySelectorAll(selector);
const key = 'maza.lista.v1';
const activeIds = new Set(JSON.parse(one('#active-products').textContent));
const read = () => Object.fromEntries(
  Object.entries(JSON.parse(localStorage.getItem(key) || '{}')).filter(([id]) => activeIds.has(id))
);
let list = read();
const products = JSON.parse(one('#products')?.textContent || '{}');
const units = () => Object.values(list).reduce((sum, n) => sum + n, 0);
const entries = () => Object.entries(list).filter(([id]) => products[id]);
const update = () => {
  one('#count').textContent = units();
  if (one('#units')) one('#units').textContent = units();
};
function save() {
  localStorage.setItem(key, JSON.stringify(list));
  update();
}
function toggle(button, target) {
  button.onclick = () => {
    target.hidden = !target.hidden;
    button.setAttribute('aria-expanded', String(!target.hidden));
  };
}
toggle(one('#chat'), one('#options'));
one('#burger').onclick = event => {
  const open = one('#menu').classList.toggle('open');
  event.currentTarget.setAttribute('aria-expanded', String(open));
};
all('#filters select').forEach(s => s.onchange = () => s.form.requestSubmit());
all('.closeBox').forEach(btn => btn.onclick = () => btn.closest('dialog').close());
all('dialog').forEach(d => d.onclick = event => {
  if (event.target === d && !d.matches(':hover')) d.close();
});

const viewer = document.querySelector('#photoViewer');
if (viewer) {
  const frame = viewer.querySelector('.photoFrame');
  const image = frame.querySelector('img');
  const zoom = viewer.querySelector('.zoomPhoto');
  function setZoom(enlarged) {
    frame.classList.toggle('enlarged', enlarged);
    zoom.textContent = enlarged ? '1×' : '2×';
    zoom.setAttribute('aria-label', enlarged ? 'Ver imagen completa' : 'Ampliar al doble');
    frame.scrollLeft = (frame.scrollWidth - frame.clientWidth) / 2;
    frame.scrollTop = (frame.scrollHeight - frame.clientHeight) / 2;
  }
  zoom.onclick = image.onclick = () => setZoom(!frame.classList.contains('enlarged'));
  all('.photoOpen').forEach(button => button.onclick = () => {
    const source = button.querySelector('img');
    image.src = source.src;
    image.alt = source.alt;
    viewer.querySelector('strong').textContent = source.alt;
    viewer.showModal();
    setZoom(false);
  });
}

let timer;
all('.product').forEach(card => {
  const id = card.dataset.id;
  card.querySelector('.detail').onclick = () => card.querySelector('dialog').showModal();
  card.querySelector('.add').onclick = () => {
    const input = card.querySelector('input');
    if (!input.reportValidity()) return;
    list[id] = (list[id] || 0) + input.valueAsNumber;
    save();
    one('#notice').hidden = false;
    clearTimeout(timer);
    timer = setTimeout(() => one('#notice').hidden = true, 3000);
  };
});

function renderList() {
  const rows = one('#rows');
  if (!rows) return;
  rows.replaceChildren();
  one('#summary').hidden = !entries().length;
  if (!entries().length) rows.textContent = 'Tu lista está vacía. Añade repuestos desde el catálogo.';
  for (const [id, n] of entries()) {
    const product = products[id];
    const row = one('#row').content.firstElementChild.cloneNode(true);
    if (product.imagen) row.querySelector('img').src = product.imagen;
    else row.querySelector('img').replaceWith('Sin foto');
    row.querySelector('h3').textContent = product.nombre + ' ' + product.marca;
    row.querySelector('b').textContent = product.codigo;
    const qty = row.querySelector('input');
    qty.value = n;
    qty.oninput = () => {
      if (!qty.checkValidity()) return;
      list[id] = qty.valueAsNumber;
      save();
    };
    qty.onchange = () => qty.value = list[id];
    row.querySelector('button').onclick = () => {
      delete list[id];
      save();
      renderList();
    };
    rows.append(row);
  }
  one('#empty').onclick = () => {
    if (!confirm('¿Vaciar tu lista de repuestos?')) return;
    list = {};
    save();
    renderList();
  };
}
function refresh() {
  list = read();
  if (one('#rows')) {
    list = Object.fromEntries(entries());
    save();
  }
  update();
  renderList();
}
window.addEventListener('pageshow', refresh);
window.addEventListener('storage', refresh);
refresh();

const greeting = 'Hola, Auto Repuestos MAZA.\n\nLes escribo desde su página web.';
all('[data-quote]').forEach(btn => btn.onclick = () => {
  if (!one('#rows') && units()) {
    location.href = '/lista';
    return;
  }
  const lines = entries().map(([id,n], index) => {
    const p = products[id];
    const name = [p.nombre, p.marca].filter(Boolean).join(' ');
    return [
      `*${index + 1}.* ${name}`,
      `Código: *${p.codigo.trim()}*`,
      `Cantidad: *${n}* ${n === 1 ? 'unidad' : 'unidades'}`
    ].join('\n');
  });
  all('#quote a').forEach(link => {
    const msg = [greeting + ' Me gustaría solicitar una cotización' +
      (lines.length ? ' de los siguientes productos:' : '.'), ...lines];
    if (lines.length) msg.push('Total de unidades solicitadas: ' + units() + '.');
    msg.push('¿Podrían confirmarme los precios y la disponibilidad? Muchas gracias.');
    link.href = link.href.split('?')[0] + '?text=' + encodeURIComponent(msg.join('\n\n'));
  });
  one('#quote').showModal();
});

const form = one('#wholesale');
if (form) form.onsubmit = event => {
  event.preventDefault();
  const branch = form.elements.sucursal;
  const lines = [greeting + ' Me gustaría solicitar una cotización por volumen.\n'];
  for (const [name, value] of new FormData(form)) {
    if (value.trim() && name !== 'sucursal') lines.push(name + ': ' + value.trim());
  }
  window.open('https://wa.me/591' + branch.value + '?text=' +
    encodeURIComponent(lines.join('\n')), '_blank', 'noopener');
};
