// Masala Corner: everything the page does in the browser.
//
// Sections below:
//   helpers  ->  state  ->  routing (which tab is shown)  ->  menu  ->  cart
//   ->  my orders  ->  kitchen  ->  start
//
// The browser talks to the app only through these JSON URLs:
//   GET  /api/menu                     menu + popular dishes
//   POST /api/orders                   place an order
//   GET  /api/orders/<code>            order status
//   /api/kitchen/...                   staff only (needs the PIN)

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const rupee = n => "₹" + Number(n).toLocaleString("en-IN");
const h = (tag, attrs = {}, ...kids) => {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid instanceof Node ? kid : document.createTextNode(kid));
  return el;
};
function toast(msg) {
  const t = h("div", { class: "toast", role: "status" }, msg);
  document.body.append(t);
  setTimeout(() => t.remove(), 2600);
}
function ago(iso) {
  const s = Math.max(0, Math.round((Date.now() - new Date(iso)) / 1000));
  if (s < 60) return "just now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min ago`;
  const hr = Math.round(m / 60);
  return `${hr} hour${hr === 1 ? "" : "s"} ago`;
}
async function api(url, { method = "GET", body, pin } = {}) {
  const headers = {};
  if (body) headers["Content-Type"] = "application/json";
  if (pin) headers["X-Kitchen-Pin"] = pin;
  const res = await fetch(url, { method, headers, body: body ? JSON.stringify(body) : undefined, cache: "no-store" });
  let data = {};
  try { data = await res.json(); } catch {}
  if (!res.ok) throw Object.assign(new Error(data.error || `Something went wrong (HTTP ${res.status})`), { status: res.status });
  return data;
}

/* ---------------- state ---------------- */
const TAX_PERCENT = 5;
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } },
  set(k, v) { localStorage.setItem(k, JSON.stringify(v)); },
};
let menu = [], popular = [], activeCat = null;
let cart = store.get("mc_cart", {});            // { itemId: qty }
let myOrders = store.get("mc_orders", []);      // [code, ...] newest first
let freshCode = null;

/* ---------------- routing ---------------- */
let timers = [];
function show(view) {
  timers.forEach(clearInterval); timers = [];
  for (const v of ["menu", "orders", "kitchen"]) $(`#view-${v}`).hidden = v !== view;
  $$("nav a").forEach(a => a.classList.toggle("on", a.dataset.view === view));
  closeCart();
  if (view === "orders") { renderOrders(); timers.push(setInterval(renderOrders, 5000)); }
  if (view === "kitchen") openKitchen();
  if (view === "menu") loadMenu();
  window.scrollTo({ top: 0 });
}
const route = () => {
  const v = location.hash.slice(1);
  show(["menu", "orders", "kitchen"].includes(v) ? v : "menu");
};
addEventListener("hashchange", route);

/* ---------------- menu ---------------- */
async function loadMenu() {
  try {
    const data = await api("/api/menu");
    menu = data.items; popular = data.popular;
    // drop cart lines for dishes that disappeared or sold out
    for (const id of Object.keys(cart)) {
      const it = menu.find(m => m.id == id);
      if (!it || !it.available) delete cart[id];
    }
    store.set("mc_cart", cart);
    renderMenu(); renderCart();
  } catch (e) {
    $("#menu-list").replaceChildren(h("p", { class: "error" }, "Couldn't load the menu. " + e.message));
  }
}
function categories() { return [...new Set(menu.map(m => m.category))]; }
const slug = s => "cat-" + s.toLowerCase().replace(/[^a-z]+/g, "-");

function renderMenu() {
  if (!categories().includes(activeCat)) activeCat = categories()[0];
  $("#cats").replaceChildren(...categories().map(c =>
    h("button", { class: c === activeCat ? "on" : "", onclick: e => {
      activeCat = c;
      $$("#cats button").forEach(b => b.classList.toggle("on", b === e.target));
      document.getElementById(slug(c)).scrollIntoView({ behavior: "smooth", block: "start" });
    } }, c)));
  $("#menu-list").replaceChildren(...categories().map(c =>
    h("div", { class: "cat" },
      h("h2", { id: slug(c) }, c),
      h("div", { class: "grid" }, menu.filter(m => m.category === c).map(dishCard)))));
}
function dishCard(m) {
  const qty = cart[m.id] || 0;
  const isPopular = popular.includes(m.id);
  const control = !m.available
    ? h("span", { class: "soldout" }, "Sold out")
    : qty
      ? stepper(m.id, qty)
      : h("button", { class: "add", onclick: () => setQty(m.id, 1), "aria-label": `Add ${m.name}` }, "Add");
  return h("article", { class: "dish" + (m.available ? "" : " out") },
    h("div", { class: "top" },
      h("div", { class: "emoji", "aria-hidden": "true" }, m.emoji),
      h("div", {},
        h("h3", {}, h("span", { class: "mark", style: `--c:var(--${m.veg ? "veg" : "nonveg"})`, title: m.veg ? "Vegetarian" : "Non-vegetarian" }), m.name),
        h("p", {}, m.description),
        isPopular && m.available ? h("span", { class: "badge" }, "🔥 Popular today") : null)),
    h("div", { class: "bottom" }, h("span", { class: "price" }, rupee(m.price)), control));
}
function stepper(id, qty, small = false) {
  const item = menu.find(m => m.id == id);
  return h("span", { class: "stepper" + (small ? " sm" : "") },
    h("button", { onclick: () => setQty(id, qty - 1), "aria-label": `Remove one ${item?.name || ""}` }, "−"),
    h("span", { "aria-live": "polite" }, qty),
    h("button", { onclick: () => setQty(id, qty + 1), "aria-label": `Add one more ${item?.name || ""}` }, "+"));
}
function setQty(id, qty) {
  qty = Math.max(0, Math.min(20, qty));
  if (qty) cart[id] = qty; else delete cart[id];
  store.set("mc_cart", cart);
  renderMenu(); renderCart();
}

/* ---------------- cart ---------------- */
function cartLines() {
  return Object.entries(cart).map(([id, qty]) => ({ item: menu.find(m => m.id == id), qty })).filter(l => l.item);
}
function totals() {
  const sub = cartLines().reduce((s, l) => s + l.item.price * l.qty, 0);
  const tax = Math.floor((sub * TAX_PERCENT + 50) / 100); // same rounding as the server
  return { sub, tax, total: sub + tax, count: cartLines().reduce((s, l) => s + l.qty, 0) };
}
function renderCart() {
  const lines = cartLines();
  const t = totals();
  $("#cart-lines").replaceChildren(...(lines.length
    ? lines.map(l => h("div", { class: "line" },
        h("span", {}, h("span", { class: "mark", style: `--c:var(--${l.item.veg ? "veg" : "nonveg"})` }), l.item.name),
        stepper(l.item.id, l.qty, true),
        h("span", { class: "amt" }, rupee(l.item.price * l.qty))))
    : [h("p", { class: "empty" }, "Your order is empty. Tap “Add” on any dish.")]));
  $("#cart-sums").hidden = !lines.length;
  $("#sum-sub").textContent = rupee(t.sub);
  $("#sum-tax").textContent = rupee(t.tax);
  $("#sum-total").textContent = rupee(t.total);
  $("#place").disabled = !lines.length;
  $("#place").textContent = lines.length ? `Place order · ${rupee(t.total)}` : "Place order";
  $("#mobile-bar").hidden = !lines.length;
  $("#mb-items").textContent = `${t.count} item${t.count === 1 ? "" : "s"} · ${rupee(t.total)}`;
}
function openCart() { $("#cart").classList.add("open"); $("#scrim").hidden = false; }
function closeCart() { $("#cart").classList.remove("open"); $("#scrim").hidden = true; }
$("#mobile-bar").addEventListener("click", openCart);
$("#cart-close").addEventListener("click", closeCart);
$("#scrim").addEventListener("click", closeCart);

// table options + remembered name/table
(() => {
  const sel = $("#checkout").table;
  for (let i = 1; i <= 12; i++) sel.append(h("option", { value: `Table ${i}` }, `Table ${i}`));
  sel.append(h("option", { value: "Takeaway" }, "Takeaway"));
  const me = store.get("mc_me", {});
  if (me.customer) $("#checkout").customer.value = me.customer;
  if (me.table) sel.value = me.table;
})();

$("#checkout").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target;
  $("#cart-error").textContent = "";
  $("#place").disabled = true;
  $("#place").textContent = "Placing order…";
  try {
    const body = {
      customer: f.customer.value, table: f.table.value, note: f.note.value,
      items: Object.entries(cart).map(([id, qty]) => ({ id: +id, qty })),
    };
    const { order } = await api("/api/orders", { method: "POST", body });
    store.set("mc_me", { customer: f.customer.value, table: f.table.value });
    myOrders = [order.code, ...myOrders.filter(c => c !== order.code)].slice(0, 10);
    store.set("mc_orders", myOrders);
    cart = {}; store.set("mc_cart", cart);
    f.note.value = "";
    freshCode = order.code;
    updateOrderCount();
    location.hash = "#orders";
    toast(`Order ${order.code} placed! 🎉`);
  } catch (err) {
    $("#cart-error").textContent = err.message;
    if (err.status === 409) loadMenu();
    renderCart();
  }
});

/* ---------------- my orders ---------------- */
const STEPS = [
  { key: "received", icon: "📝", label: "Received" },
  { key: "preparing", icon: "👨‍🍳", label: "Preparing" },
  { key: "ready", icon: "🔔", label: "Ready" },
  { key: "served", icon: "✅", label: "Served" },
];
function updateOrderCount() {
  $("#order-count").hidden = !myOrders.length;
  $("#order-count").textContent = myOrders.length;
}
async function renderOrders() {
  const box = $("#orders");
  if (!myOrders.length) {
    box.replaceChildren(h("div", { class: "order" },
      h("p", { class: "empty", style: "margin:0 0 10px" }, "You haven't ordered anything yet."),
      h("a", { class: "link", href: "#menu" }, "Browse the menu →")));
    return;
  }
  const results = await Promise.all(myOrders.map(c => api(`/api/orders/${c}`).then(d => d.order).catch(e => ({ code: c, missing: e.status === 404 }))));
  const keep = results.filter(o => !o.missing);
  if (keep.length !== results.length) { myOrders = keep.map(o => o.code); store.set("mc_orders", myOrders); updateOrderCount(); }
  box.replaceChildren(...keep.map(orderCard));
}
function orderCard(o) {
  if (!o.items) return h("div", { class: "order" }, h("p", { class: "error" }, `Couldn't load order ${o.code}. Retrying…`));
  const idx = STEPS.findIndex(s => s.key === o.status);
  const msg = { received: "The kitchen has your order.", preparing: "Your food is being cooked.", ready: "Your food is ready! 🔔", served: "Enjoy your meal!" }[o.status];
  return h("article", { class: "order" + (o.code === freshCode ? " fresh" : "") },
    h("div", { class: "head" },
      h("div", {}, h("div", { class: "meta" }, "Order"), h("div", { class: "code" }, o.code)),
      h("div", { class: "meta", style: "text-align:right" }, `${o.table} · ${o.customer}`, h("br"), ago(o.created_at))),
    h("div", { class: "track", role: "img", "aria-label": `Status: ${o.status}` },
      h("div", { class: "fill", style: `width:${(idx / 3) * 75}%` }),
      STEPS.map((s, i) => h("div", { class: "step" + (i < idx ? " done" : i === idx ? " now" : "") }, h("i", {}, s.icon), s.label))),
    h("p", { style: "margin:0 0 10px;font-weight:600" }, msg),
    h("ul", { class: "items" }, o.items.map(i => h("li", {}, h("span", {}, `${i.qty} × ${i.name}`), h("span", {}, rupee(i.price * i.qty))))),
    o.note ? h("p", { class: "meta", style: "margin:6px 0 0" }, "Note: " + o.note) : null,
    h("div", { class: "foot" },
      h("b", {}, `Total ${rupee(o.total)}`, h("span", { class: "meta", style: "font-weight:400" }, " incl. GST")),
      o.has_receipt ? h("a", { class: "link", href: `/receipts/${o.code}`, target: "_blank", rel: "noopener" }, "View receipt ↗") : null));
}

/* ---------------- kitchen ---------------- */
const pinKey = "mc_pin";
const NEXT = { received: ["preparing", "Start preparing"], preparing: ["ready", "Mark ready"], ready: ["served", "Mark served"] };
async function openKitchen() {
  const pin = sessionStorage.getItem(pinKey);
  $("#pin-form").hidden = !!pin;
  $("#kitchen").hidden = !pin;
  if (!pin) { $("#pin-form").pin.focus(); return; }
  await refreshKitchen();
  timers.push(setInterval(refreshKitchen, 5000));
}
$("#pin-form").addEventListener("submit", async e => {
  e.preventDefault();
  const pin = e.target.pin.value.trim();
  $("#pin-error").textContent = "";
  try {
    await api("/api/kitchen/login", { method: "POST", pin });
    sessionStorage.setItem(pinKey, pin);
    e.target.reset();
    openKitchen();
  } catch (err) { $("#pin-error").textContent = err.message; }
});
$("#lock").addEventListener("click", () => { sessionStorage.removeItem(pinKey); timers.forEach(clearInterval); timers = []; openKitchen(); });

async function refreshKitchen() {
  const pin = sessionStorage.getItem(pinKey);
  if (!pin) return;
  try {
    const [{ orders }, m] = await Promise.all([api("/api/kitchen/orders", { pin }), api("/api/menu")]);
    menu = m.items;
    renderBoard(orders);
    renderAvail();
  } catch (err) {
    if (err.status === 401) { sessionStorage.removeItem(pinKey); openKitchen(); }
    else toast(err.message);
  }
}
function renderBoard(orders) {
  const open = orders.filter(o => o.status !== "served").length;
  $("#k-summary").textContent = open ? `${open} open order${open === 1 ? "" : "s"}` : "No open orders right now";
  $("#board").replaceChildren(...STEPS.map(s => {
    const list = orders.filter(o => o.status === s.key);
    if (s.key !== "served") list.reverse(); // oldest first for open orders
    return h("div", { class: "col" },
      h("h3", {}, `${s.icon} ${s.label}`, h("span", {}, list.length)),
      list.length ? list.map(ticket) : h("p", { class: "empty", style: "padding:4px" }, "—"));
  }));
}
function ticket(o) {
  const mins = (Date.now() - new Date(o.created_at)) / 60000;
  const next = NEXT[o.status];
  return h("div", { class: "ticket" + (o.status !== "served" && mins > 20 ? " late" : "") },
    h("div", { class: "t1" }, h("span", {}, o.table), h("span", {}, o.code)),
    h("div", { class: "t2" }, `${o.customer} · ${ago(o.created_at)}`),
    h("ul", {}, o.items.map(i => h("li", {}, `${i.qty} × ${i.name}`))),
    o.note ? h("div", { class: "note" }, "📝 " + o.note) : null,
    next ? h("button", { onclick: async e => {
      e.target.disabled = true;
      try { await api(`/api/kitchen/orders/${o.id}/status`, { method: "POST", body: { status: next[0] }, pin: sessionStorage.getItem(pinKey) }); }
      catch (err) { toast(err.message); }
      refreshKitchen();
    } }, next[1]) : null);
}
function renderAvail() {
  $("#avail").replaceChildren(...menu.map(m =>
    h("label", {},
      h("input", { type: "checkbox", checked: m.available, onchange: async e => {
        try {
          await api(`/api/kitchen/menu/${m.id}`, { method: "POST", body: { available: e.target.checked }, pin: sessionStorage.getItem(pinKey) });
          toast(`${m.name} is now ${e.target.checked ? "available" : "sold out"}`);
        } catch (err) { toast(err.message); e.target.checked = !e.target.checked; }
      } }),
      h("span", {}, m.emoji + " " + m.name))));
}

/* ---------------- start ---------------- */
updateOrderCount();
route();
