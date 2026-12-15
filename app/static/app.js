// app.js: everything the page does in the browser.
//
// Sections below:
//   1 helpers  ->  2 saved data  ->  3 tabs  ->  4 menu  ->  5 cart  ->  6 my orders  ->  7 kitchen  ->  8 start
//
// The browser talks to the app only through these addresses (they answer with JSON):
//   GET  /api/menu                     menu + popular dishes
//   POST /api/orders                   place an order
//   GET  /api/orders/<code>            order status
//   /api/kitchen/...                   staff only (needs the PIN)

/* ======================= 1. HELPERS ======================= */

// $("#id") finds ONE thing on the page (short for document.querySelector)
const $ = (s, el = document) => el.querySelector(s);
// $$(".class") finds ALL matching things, as a list
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
// rupee(1234) -> "₹1,234" (Indian number format)
const rupee = n => "₹" + Number(n).toLocaleString("en-IN");

// h(tag, settings, ...children) builds a piece of the page.
// Example: h("button", { class: "add", onclick: fn }, "Add")  ->  <button class="add">Add</button>
// Text is always added as plain text, so names typed by customers can't become code.
const h = (tag, attrs = {}, ...kids) => {
  const el = document.createElement(tag); // Make the element, e.g. <div>
  for (const [k, v] of Object.entries(attrs)) { // For each setting...
    if (k === "class") el.className = v; // "class" sets the CSS class
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v); // "onclick" etc. -> run v when clicked
    else if (v !== false && v != null) el.setAttribute(k, v === true ? "" : v); // anything else -> an attribute (skip false/empty)
  }
  for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid instanceof Node ? kid : document.createTextNode(kid)); // Add the children (skip empty ones)
  return el; // Give back the finished element
};

// toast("Saved!") shows a small message at the bottom for 2.6 seconds
function toast(msg) {
  const t = h("div", { class: "toast", role: "status" }, msg); // Build the message box
  document.body.append(t); // Put it on the page
  setTimeout(() => t.remove(), 2600); // Remove it after 2.6 seconds
}

// ago("2026-12-15T10:00:00Z") -> "just now" / "5 min ago" / "2 hours ago"
function ago(iso) {
  const s = Math.max(0, Math.round((Date.now() - new Date(iso)) / 1000)); // Seconds since then
  if (s < 60) return "just now"; // Under a minute
  const m = Math.round(s / 60); // Minutes
  if (m < 60) return `${m} min ago`; // Under an hour
  const hr = Math.round(m / 60); // Hours
  return `${hr} hour${hr === 1 ? "" : "s"} ago`; // "1 hour" or "2 hours"
}

// api(url, options) talks to the app's server and gives back its JSON answer.
// If the server answers with an error, it throws that error message (with the status number).
async function api(url, { method = "GET", body, pin } = {}) {
  const headers = {}; // Extra information sent with the request
  if (body) headers["Content-Type"] = "application/json"; // We're sending JSON
  if (pin) headers["X-Kitchen-Pin"] = pin; // Kitchen requests carry the PIN
  const res = await fetch(url, { method, headers, body: body ? JSON.stringify(body) : undefined, cache: "no-store" }); // Send the request and wait for the answer (never use a saved copy)
  let data = {}; // The answer's contents
  try { data = await res.json(); } catch {} // Read the JSON (ignore if it isn't JSON)
  if (!res.ok) throw Object.assign(new Error(data.error || `Something went wrong (HTTP ${res.status})`), { status: res.status }); // Not OK: throw the error message
  return data; // OK: give back the data
}

/* ======================= 2. SAVED DATA ======================= */

const TAX_PERCENT = 5; // 5% GST (the server uses the same number)

// store: saves small things in the browser (localStorage) so they survive a page reload
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } }, // Read a value, or d if there's none
  set(k, v) { localStorage.setItem(k, JSON.stringify(v)); }, // Save a value
};
let menu = [], popular = [], activeCat = null; // The dishes, today's popular dish ids, the selected category
let cart = store.get("mc_cart", {});            // The cart: { dishId: quantity }
let myOrders = store.get("mc_orders", []);      // Codes of my orders, newest first
let freshCode = null; // The order just placed (highlighted on "My orders")

/* ======================= 3. TABS (Menu / My orders / Kitchen) ======================= */

let timers = []; // Repeating refresh timers of the open tab
function show(view) { // Show one tab and hide the others
  timers.forEach(clearInterval); timers = []; // Stop the old tab's refresh timers
  for (const v of ["menu", "orders", "kitchen"]) $(`#view-${v}`).hidden = v !== view; // Hide every view except this one
  $$("nav a").forEach(a => a.classList.toggle("on", a.dataset.view === view)); // Highlight this tab
  closeCart(); // Close the phone cart if it was open
  if (view === "orders") { renderOrders(); timers.push(setInterval(renderOrders, 5000)); } // My orders: show now, then refresh every 5 seconds
  if (view === "kitchen") openKitchen(); // Kitchen: show the PIN form or the board
  if (view === "menu") loadMenu(); // Menu: (re)load the dishes
  window.scrollTo({ top: 0 }); // Jump to the top of the page
}
// route(): pick the tab from the address, e.g. ...nip.io/#orders -> "orders"
const route = () => {
  const v = location.hash.slice(1); // The part after "#"
  show(["menu", "orders", "kitchen"].includes(v) ? v : "menu"); // Unknown or empty -> the menu
};
addEventListener("hashchange", route); // Run route() whenever a tab link changes the "#" part

/* ======================= 4. MENU ======================= */

// Get the menu from the server and draw it
async function loadMenu() {
  try {
    const data = await api("/api/menu"); // Ask the server
    menu = data.items; popular = data.popular; // Remember the dishes and popular ids
    // Remove cart lines for dishes that no longer exist or are sold out
    for (const id of Object.keys(cart)) { // For each dish in the cart...
      const it = menu.find(m => m.id == id); // ...find it on the menu
      if (!it || !it.available) delete cart[id]; // Gone or sold out: take it out of the cart
    }
    store.set("mc_cart", cart); // Save the cart
    renderMenu(); renderCart(); // Draw the menu and the cart
  } catch (e) { // The server didn't answer
    $("#menu-list").replaceChildren(h("p", { class: "error" }, "Couldn't load the menu. " + e.message)); // Show an error instead
  }
}
// The category names, in menu order, without repeats: ["Starters", "Mains", ...]
function categories() { return [...new Set(menu.map(m => m.category))]; }
// "Breads & Rice" -> "cat-breads-rice" (used as an id to scroll to)
const slug = s => "cat-" + s.toLowerCase().replace(/[^a-z]+/g, "-");

// Draw the category buttons and all the dish cards
function renderMenu() {
  if (!categories().includes(activeCat)) activeCat = categories()[0]; // Nothing selected yet: select the first category
  $("#cats").replaceChildren(...categories().map(c => // One button per category
    h("button", { class: c === activeCat ? "on" : "", onclick: e => { // Highlight the selected one; when clicked:
      activeCat = c; // remember it
      $$("#cats button").forEach(b => b.classList.toggle("on", b === e.target)); // highlight only this button
      document.getElementById(slug(c)).scrollIntoView({ behavior: "smooth", block: "start" }); // scroll to that category
    } }, c))); // The button's text is the category name
  $("#menu-list").replaceChildren(...categories().map(c => // One block per category:
    h("div", { class: "cat" },
      h("h2", { id: slug(c) }, c), // its heading
      h("div", { class: "grid" }, menu.filter(m => m.category === c).map(dishCard))))); // and a card for each of its dishes
}

// Build one dish card
function dishCard(m) {
  const qty = cart[m.id] || 0; // How many are in the cart (0 if none)
  const isPopular = popular.includes(m.id); // Is it in today's top 3?
  const control = !m.available // The control at the bottom right:
    ? h("span", { class: "soldout" }, "Sold out") // sold out -> "Sold out" text
    : qty
      ? stepper(m.id, qty) // in the cart -> "− 2 +"
      : h("button", { class: "add", onclick: () => setQty(m.id, 1), "aria-label": `Add ${m.name}` }, "Add"); // otherwise -> "Add" button
  return h("article", { class: "dish" + (m.available ? "" : " out") }, // The card (faded if sold out)
    h("div", { class: "top" },
      h("div", { class: "emoji", "aria-hidden": "true" }, m.emoji), // Emoji tile
      h("div", {},
        h("h3", {}, h("span", { class: "mark", style: `--c:var(--${m.veg ? "veg" : "nonveg"})`, title: m.veg ? "Vegetarian" : "Non-vegetarian" }), m.name), // Veg/non-veg mark + name
        h("p", {}, m.description), // Description
        isPopular && m.available ? h("span", { class: "badge" }, "🔥 Popular today") : null)), // Popular badge (if popular)
    h("div", { class: "bottom" }, h("span", { class: "price" }, rupee(m.price)), control)); // Price + control
}

// Build a "− qty +" control. small = the smaller one used in the cart.
function stepper(id, qty, small = false) {
  const item = menu.find(m => m.id == id); // The dish (for the button labels)
  return h("span", { class: "stepper" + (small ? " sm" : "") },
    h("button", { onclick: () => setQty(id, qty - 1), "aria-label": `Remove one ${item?.name || ""}` }, "−"), // − button: one less
    h("span", { "aria-live": "polite" }, qty), // The number
    h("button", { onclick: () => setQty(id, qty + 1), "aria-label": `Add one more ${item?.name || ""}` }, "+")); // + button: one more
}

// Change how many of a dish are in the cart, then redraw
function setQty(id, qty) {
  qty = Math.max(0, Math.min(20, qty)); // Keep it between 0 and 20
  if (qty) cart[id] = qty; else delete cart[id]; // 0 = remove from the cart
  store.set("mc_cart", cart); // Save the cart
  renderMenu(); renderCart(); // Redraw
}

/* ======================= 5. CART ======================= */

// The cart as a list: [{ item: <dish>, qty: 2 }, ...]
function cartLines() {
  return Object.entries(cart).map(([id, qty]) => ({ item: menu.find(m => m.id == id), qty })).filter(l => l.item); // Skip dishes not on the menu
}
// Work out the totals
function totals() {
  const sub = cartLines().reduce((s, l) => s + l.item.price * l.qty, 0); // Price × quantity, added up
  const tax = Math.floor((sub * TAX_PERCENT + 50) / 100); // 5% GST, rounded to the nearest rupee (same as the server)
  return { sub, tax, total: sub + tax, count: cartLines().reduce((s, l) => s + l.qty, 0) }; // Subtotal, tax, total, number of items
}
// Draw the cart
function renderCart() {
  const lines = cartLines(); // What's in the cart
  const t = totals(); // The totals
  $("#cart-lines").replaceChildren(...(lines.length // If the cart has something:
    ? lines.map(l => h("div", { class: "line" }, // one line per dish:
        h("span", {}, h("span", { class: "mark", style: `--c:var(--${l.item.veg ? "veg" : "nonveg"})` }), l.item.name), // veg mark + name
        stepper(l.item.id, l.qty, true), // − qty +
        h("span", { class: "amt" }, rupee(l.item.price * l.qty)))) // line price
    : [h("p", { class: "empty" }, "Your order is empty. Tap “Add” on any dish.")])); // Otherwise: "empty" message
  $("#cart-sums").hidden = !lines.length; // Show totals only if the cart has something
  $("#sum-sub").textContent = rupee(t.sub); // Subtotal
  $("#sum-tax").textContent = rupee(t.tax); // GST
  $("#sum-total").textContent = rupee(t.total); // Total
  $("#place").disabled = !lines.length; // Order button: off when the cart is empty
  $("#place").textContent = lines.length ? `Place order · ${rupee(t.total)}` : "Place order"; // Order button text
  $("#mobile-bar").hidden = !lines.length; // Phone bar: only when the cart has something
  $("#mb-items").textContent = `${t.count} item${t.count === 1 ? "" : "s"} · ${rupee(t.total)}`; // Phone bar text, e.g. "3 items · ₹599"
}
function openCart() { $("#cart").classList.add("open"); $("#scrim").hidden = false; } // Phones: slide the cart up + darken the page
function closeCart() { $("#cart").classList.remove("open"); $("#scrim").hidden = true; } // Phones: slide it back down
$("#mobile-bar").addEventListener("click", openCart); // Tap the phone bar -> open the cart
$("#cart-close").addEventListener("click", closeCart); // Tap ✕ -> close it
$("#scrim").addEventListener("click", closeCart); // Tap the dark background -> close it

// Fill the table drop-down, and fill in the name/table used last time
(() => {
  const sel = $("#checkout").table; // The drop-down
  for (let i = 1; i <= 12; i++) sel.append(h("option", { value: `Table ${i}` }, `Table ${i}`)); // Table 1 ... Table 12
  sel.append(h("option", { value: "Takeaway" }, "Takeaway")); // And Takeaway
  const me = store.get("mc_me", {}); // Name and table saved from the last order
  if (me.customer) $("#checkout").customer.value = me.customer; // Fill in the name
  if (me.table) sel.value = me.table; // Select the table
})(); // Run straight away

// When "Place order" is clicked
$("#checkout").addEventListener("submit", async e => {
  e.preventDefault(); // Don't reload the page (the browser's default for forms)
  const f = e.target; // The form
  $("#cart-error").textContent = ""; // Clear any old error
  $("#place").disabled = true; // Stop double clicks
  $("#place").textContent = "Placing order…"; // Show progress
  try {
    const body = { // What we send to the server
      customer: f.customer.value, table: f.table.value, note: f.note.value, // name, table, note
      items: Object.entries(cart).map(([id, qty]) => ({ id: +id, qty })), // the cart, as [{ id, qty }]
    };
    const { order } = await api("/api/orders", { method: "POST", body }); // Send it; the server answers with the new order
    store.set("mc_me", { customer: f.customer.value, table: f.table.value }); // Remember name and table for next time
    myOrders = [order.code, ...myOrders.filter(c => c !== order.code)].slice(0, 10); // Add the code to my orders (keep the last 10)
    store.set("mc_orders", myOrders); // Save my orders
    cart = {}; store.set("mc_cart", cart); // Empty the cart
    f.note.value = ""; // Clear the note
    freshCode = order.code; // Highlight this order on the next page
    updateOrderCount(); // Update the number badge on the tab
    location.hash = "#orders"; // Go to "My orders"
    toast(`Order ${order.code} placed! 🎉`); // Show a message
  } catch (err) { // The server said no (or didn't answer)
    $("#cart-error").textContent = err.message; // Show why
    if (err.status === 409) loadMenu(); // 409 = something sold out: reload the menu (removes it from the cart)
    renderCart(); // Turn the button back on
  }
});

/* ======================= 6. MY ORDERS ======================= */

// The 4 steps of an order, in order
const STEPS = [
  { key: "received", icon: "📝", label: "Received" },
  { key: "preparing", icon: "👨‍🍳", label: "Preparing" },
  { key: "ready", icon: "🔔", label: "Ready" },
  { key: "served", icon: "✅", label: "Served" },
];
// Update the number badge on the "My orders" tab
function updateOrderCount() {
  $("#order-count").hidden = !myOrders.length; // Hide it if there are no orders
  $("#order-count").textContent = myOrders.length; // The number
}
// Load and draw my orders (runs every 5 seconds while the tab is open)
async function renderOrders() {
  const box = $("#orders"); // Where the cards go
  if (!myOrders.length) { // No orders yet:
    box.replaceChildren(h("div", { class: "order" },
      h("p", { class: "empty", style: "margin:0 0 10px" }, "You haven't ordered anything yet."), // say so
      h("a", { class: "link", href: "#menu" }, "Browse the menu →"))); // and link to the menu
    return; // Done
  }
  const results = await Promise.all(myOrders.map(c => api(`/api/orders/${c}`).then(d => d.order).catch(e => ({ code: c, missing: e.status === 404 })))); // Ask the server for every order at the same time
  const keep = results.filter(o => !o.missing); // Drop orders the server no longer has
  if (keep.length !== results.length) { myOrders = keep.map(o => o.code); store.set("mc_orders", myOrders); updateOrderCount(); } // ...and forget them
  box.replaceChildren(...keep.map(orderCard)); // Draw one card per order
}
// Build one order card
function orderCard(o) {
  if (!o.items) return h("div", { class: "order" }, h("p", { class: "error" }, `Couldn't load order ${o.code}. Retrying…`)); // Couldn't load it this time
  const idx = STEPS.findIndex(s => s.key === o.status); // Current step number: 0, 1, 2 or 3
  const msg = { received: "The kitchen has your order.", preparing: "Your food is being cooked.", ready: "Your food is ready! 🔔", served: "Enjoy your meal!" }[o.status]; // Message for the current step
  return h("article", { class: "order" + (o.code === freshCode ? " fresh" : "") }, // The card (highlighted if just placed)
    h("div", { class: "head" }, // Top row:
      h("div", {}, h("div", { class: "meta" }, "Order"), h("div", { class: "code" }, o.code)), // code on the left
      h("div", { class: "meta", style: "text-align:right" }, `${o.table} · ${o.customer}`, h("br"), ago(o.created_at))), // table, name, time on the right
    h("div", { class: "track", role: "img", "aria-label": `Status: ${o.status}` }, // Progress tracker:
      h("div", { class: "fill", style: `width:${(idx / 3) * 75}%` }), // green line, as long as the progress
      STEPS.map((s, i) => h("div", { class: "step" + (i < idx ? " done" : i === idx ? " now" : "") }, h("i", {}, s.icon), s.label))), // the 4 steps (done / now / not yet)
    h("p", { style: "margin:0 0 10px;font-weight:600" }, msg), // Status message
    h("ul", { class: "items" }, o.items.map(i => h("li", {}, h("span", {}, `${i.qty} × ${i.name}`), h("span", {}, rupee(i.price * i.qty))))), // The dishes
    o.note ? h("p", { class: "meta", style: "margin:6px 0 0" }, "Note: " + o.note) : null, // The note (if any)
    h("div", { class: "foot" }, // Bottom row:
      h("b", {}, `Total ${rupee(o.total)}`, h("span", { class: "meta", style: "font-weight:400" }, " incl. GST")), // total
      o.has_receipt ? h("a", { class: "link", href: `/receipts/${o.code}`, target: "_blank", rel: "noopener" }, "View receipt ↗") : null)); // receipt link (opens a new tab)
}

/* ======================= 7. KITCHEN ======================= */

const pinKey = "mc_pin"; // Where the PIN is kept while the browser tab is open (sessionStorage)
// For each status: [the next status, the button text]
const NEXT = { received: ["preparing", "Start preparing"], preparing: ["ready", "Mark ready"], ready: ["served", "Mark served"] };

// Show the PIN form, or (if the PIN is known) the board
async function openKitchen() {
  const pin = sessionStorage.getItem(pinKey); // The PIN entered earlier (if any)
  $("#pin-form").hidden = !!pin; // PIN known -> hide the form
  $("#kitchen").hidden = !pin; // PIN known -> show the board
  if (!pin) { $("#pin-form").pin.focus(); return; } // No PIN: put the cursor in the PIN box and stop
  await refreshKitchen(); // Load the board now
  timers.push(setInterval(refreshKitchen, 5000)); // ...and every 5 seconds
}
// When the PIN form is sent
$("#pin-form").addEventListener("submit", async e => {
  e.preventDefault(); // Don't reload the page
  const pin = e.target.pin.value.trim(); // The PIN typed in
  $("#pin-error").textContent = ""; // Clear any old error
  try {
    await api("/api/kitchen/login", { method: "POST", pin }); // Ask the server if it's right
    sessionStorage.setItem(pinKey, pin); // Right: remember it (until this browser tab closes)
    e.target.reset(); // Clear the box
    openKitchen(); // Show the board
  } catch (err) { $("#pin-error").textContent = err.message; } // Wrong: show "Wrong PIN."
});
// "🔒 Lock": forget the PIN, stop refreshing, show the PIN form again
$("#lock").addEventListener("click", () => { sessionStorage.removeItem(pinKey); timers.forEach(clearInterval); timers = []; openKitchen(); });

// Load the orders and the menu, then draw the board and the checkboxes
async function refreshKitchen() {
  const pin = sessionStorage.getItem(pinKey); // The PIN
  if (!pin) return; // Locked: nothing to do
  try {
    const [{ orders }, m] = await Promise.all([api("/api/kitchen/orders", { pin }), api("/api/menu")]); // Ask for both at the same time
    menu = m.items; // Remember the menu
    renderBoard(orders); // Draw the board
    renderAvail(); // Draw the checkboxes
  } catch (err) {
    if (err.status === 401) { sessionStorage.removeItem(pinKey); openKitchen(); } // PIN no longer accepted: back to the PIN form
    else toast(err.message); // Other problem: show it
  }
}
// Draw the 4 columns
function renderBoard(orders) {
  const open = orders.filter(o => o.status !== "served").length; // How many orders aren't served yet
  $("#k-summary").textContent = open ? `${open} open order${open === 1 ? "" : "s"}` : "No open orders right now"; // Summary text
  $("#board").replaceChildren(...STEPS.map(s => { // One column per step
    const list = orders.filter(o => o.status === s.key); // Orders with this status
    if (s.key !== "served") list.reverse(); // Open orders: oldest first (cook those first)
    return h("div", { class: "col" },
      h("h3", {}, `${s.icon} ${s.label}`, h("span", {}, list.length)), // Column heading + count
      list.length ? list.map(ticket) : h("p", { class: "empty", style: "padding:4px" }, "—")); // The tickets, or "—" if none
  }));
}
// Build one order ticket
function ticket(o) {
  const mins = (Date.now() - new Date(o.created_at)) / 60000; // Minutes since it was ordered
  const next = NEXT[o.status]; // The next status + button text (none for "served")
  return h("div", { class: "ticket" + (o.status !== "served" && mins > 20 ? " late" : "") }, // Ticket (red time if waiting over 20 minutes)
    h("div", { class: "t1" }, h("span", {}, o.table), h("span", {}, o.code)), // Table + code
    h("div", { class: "t2" }, `${o.customer} · ${ago(o.created_at)}`), // Name + time
    h("ul", {}, o.items.map(i => h("li", {}, `${i.qty} × ${i.name}`))), // Dishes
    o.note ? h("div", { class: "note" }, "📝 " + o.note) : null, // Note (if any)
    next ? h("button", { onclick: async e => { // The button (if there's a next step). When clicked:
      e.target.disabled = true; // stop double clicks
      try { await api(`/api/kitchen/orders/${o.id}/status`, { method: "POST", body: { status: next[0] }, pin: sessionStorage.getItem(pinKey) }); } // tell the server the new status
      catch (err) { toast(err.message); } // show any problem
      refreshKitchen(); // redraw the board
    } }, next[1]) : null); // Button text, e.g. "Mark ready"
}
// Draw one checkbox per dish (ticked = available)
function renderAvail() {
  $("#avail").replaceChildren(...menu.map(m =>
    h("label", {},
      h("input", { type: "checkbox", checked: m.available, onchange: async e => { // The checkbox. When ticked/unticked:
        try {
          await api(`/api/kitchen/menu/${m.id}`, { method: "POST", body: { available: e.target.checked }, pin: sessionStorage.getItem(pinKey) }); // tell the server
          toast(`${m.name} is now ${e.target.checked ? "available" : "sold out"}`); // confirm
        } catch (err) { toast(err.message); e.target.checked = !e.target.checked; } // failed: show why and undo the tick
      } }),
      h("span", {}, m.emoji + " " + m.name)))); // Emoji + dish name next to the checkbox
}

/* ======================= 8. START ======================= */

updateOrderCount(); // Show the "My orders" badge
route(); // Show the tab from the address (the menu by default)
