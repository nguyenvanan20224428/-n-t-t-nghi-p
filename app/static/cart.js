const storageKey = 'flashscale-cart-v1';
const cartList = document.getElementById('cart-lines');
const checkout = document.getElementById('checkout');
const receipt = document.getElementById('receipt');
let cart = {};
try {
  const saved = JSON.parse(localStorage.getItem(storageKey));
  if (saved && typeof saved === 'object' && !Array.isArray(saved)) {
    cart = Object.fromEntries(Object.entries(saved).filter(([id, count]) =>
      /^[a-z0-9]+$/.test(id) && Number.isInteger(count) && count > 0 && count <= 99));
  }
} catch { /* A fresh tab can start with an empty cart. */ }
let names = {};
let placing = false;

function renderCart() {
  cartList.replaceChildren();
  let units = 0;
  for (const [id, count] of Object.entries(cart)) {
    units += count;
    const line = document.createElement('li');
    line.textContent = (names[id] || id) + ' × ' + count;
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.textContent = 'Bớt 1';
    remove.disabled = placing;
    remove.addEventListener('click', () => changeQuantity(id, -1));
    line.append(' ', remove);
    cartList.append(line);
  }
  if (!units) cartList.textContent = 'Giỏ hàng đang trống.';
  document.getElementById('units').textContent = String(units);
  checkout.disabled = placing || !units;
  document.querySelectorAll('[data-add]').forEach(button => {
    button.disabled = placing || (cart[button.dataset.add] || 0) >= 99;
  });
}

function saveCart() {
  try { localStorage.setItem(storageKey, JSON.stringify(cart)); } catch { /* Keep the in-page cart. */ }
  renderCart();
}

function changeQuantity(id, by) {
  if (placing) return;
  cart[id] = Math.min(99, (cart[id] || 0) + by);
  if (cart[id] <= 0) delete cart[id];
  receipt.textContent = '';
  saveCart();
}

document.querySelectorAll('[data-add]').forEach(button => {
  button.addEventListener('click', () => changeQuantity(button.dataset.add, 1));
});

checkout.addEventListener('click', async () => {
  if (placing) return;
  placing = true;
  renderCart();
  try {
    const response = await fetch('/api/orders/preview', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({items: cart})
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || 'Vui lòng thử lại.');
    const total = new Intl.NumberFormat('vi-VN', {style: 'currency', currency: 'VND'}).format(result.total_vnd);
    receipt.textContent = 'Đơn mô phỏng ' + result.reference + ' · ' + result.units + ' sản phẩm · ' + total;
    cart = {};
    saveCart();
  } catch (error) {
    receipt.textContent = 'Chưa xử lý được đơn. ' + error.message;
  } finally {
    placing = false;
    renderCart();
  }
});

renderCart();
fetch('/api/products').then(response => response.json()).then(products => {
  names = Object.fromEntries(products.map(item => [item.id, item.name]));
  renderCart();
}).catch(() => { /* Product codes still identify saved cart lines. */ });
