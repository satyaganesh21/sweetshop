/* ---- Config: loaded from SQLite StoreSetting ---- */
const BOOTSTRAP = (() => {
  try {
    return JSON.parse(document.getElementById("sb-bootstrap")?.textContent || "{}");
  } catch {
    return {};
  }
})();

const CONFIG = {
  whatsappNumber: "919999999999",
  instagramUrl: "https://www.instagram.com/",
  facebookUrl: "https://www.facebook.com/",
  deliveryFee: 40,
  freeAbove: 999,
  upiEnabled: true,
  ...(BOOTSTRAP.config || {}),
};
const DELIVERY_FEE = CONFIG.deliveryFee, FREE_ABOVE = CONFIG.freeAbove;
const PROMOS = { SWEET20: { pct: .2 }, FREESHIP: { ship: true } };

const U = id => `https://images.unsplash.com/photo-${id}?auto=format&fit=crop&w=500&q=70`;
let PRODUCTS = Array.isArray(BOOTSTRAP.products) ? BOOTSTRAP.products : [];
const CATS = Array.isArray(BOOTSTRAP.cats) ? BOOTSTRAP.cats : [["all", "All sweets"]];

/* ---- Helpers ---- */
const $ = s => document.querySelector(s);
const inr = n => "₹" + Math.round(n).toLocaleString("en-IN");
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} }
};
const FB = "data:image/svg+xml;utf8," + encodeURIComponent(`<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 400 300'><rect width='400' height='300' fill='#F3EAD3'/><circle cx='200' cy='150' r='92' fill='#fff' stroke='#C9A227' stroke-width='4'/><circle cx='200' cy='150' r='70' fill='none' stroke='#C9A227' stroke-dasharray='3 7'/><circle cx='200' cy='150' r='34' fill='#6B0F2A'/><circle cx='188' cy='138' r='8' fill='#C9A227'/></svg>`);

function resolveSrc(raw, width = 500) {
  if (!raw) return FB;
  const val = String(raw).trim();
  if (/^https?:\/\//i.test(val) || val.startsWith("/") || val.startsWith("data:")) {
    return val;
  }
  return `https://images.unsplash.com/photo-${val}?auto=format&fit=crop&w=${width}&q=70`;
}

function getProductImages(p, width = 500) {
  const list = [];
  if (p.image_primary) list.push(resolveSrc(p.image_primary, width));
  if (p.image_secondary) list.push(resolveSrc(p.image_secondary, width));
  if (!list.length && Array.isArray(p.imgs) && p.imgs.length) {
    p.imgs.forEach(m => {
      if (m) list.push(resolveSrc(m, width));
    });
  }
  if (!list.length) list.push(FB);
  if (list.length === 1) list.push(list[0]);
  return list;
}

document.addEventListener("error", e => { const i = e.target; if (i.tagName === "IMG" && !i.dataset.fb) { i.dataset.fb = 1; i.src = FB; } }, true);
const byId = id => PRODUCTS.find(p => p.id === id);
const stars = r => [1,2,3,4,5].map(i => `<i class="${i <= r ? "fas" : "far"} fa-star"></i>`).join("");
let toastTimer;
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("on"); clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("on"), 2600); }

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

/* ---- State ---- */
let lastAdded = null, cat = "all", query = "", sort = "pop", promo = null;
let currentUser = null, pendingCheckout = false, authMode = "login";
let cart = store.get("sb_cart", {});
function sanitizeCart() {
  Object.keys(cart).forEach(id => {
    const p = byId(+id);
    if (!p || p.stock < 1) delete cart[id];
    else cart[id] = Math.min(cart[id], p.stock);
  });
}
sanitizeCart();

/* ---- Auth UI ---- */
function updateAuthButton() {
  const btn = $("#open-auth");
  if (!btn) return;
  if (currentUser) {
    btn.innerHTML = `<i class="fas fa-user-check" style="color:var(--green)"></i>`;
    btn.title = `Signed in as ${currentUser.name}`;
  } else {
    btn.innerHTML = `<i class="fas fa-user"></i>`;
    btn.title = "Sign in or Register";
  }
}

async function fetchCurrentUser() {
  try {
    const res = await api("/api/auth/me");
    currentUser = res.authenticated ? res.user : null;
  } catch {
    currentUser = null;
  }
  updateAuthButton();
}

function renderAuthModal() {
  const close = '<button class="x" data-close aria-label="Close"><i class="fas fa-times"></i></button>';
  if (currentUser) {
    const adminBtn = currentUser.role === "admin"
      ? `<a class="btn" href="/admin">Admin Dashboard</a>`
      : "";
    $("#auth-body").innerHTML = `${close}
      <h3>Your Account</h3>
      <div class="box">
        <p><strong>${esc(currentUser.name)}</strong></p>
        <p class="meta">${esc(currentUser.email)}${currentUser.phone ? " · " + esc(currentUser.phone) : ""}</p>
      </div>
      <div style="display:flex;gap:10px;flex-wrap:wrap">
        ${adminBtn}
        <button class="btn wine" id="auth-view-orders">View My Orders</button>
        <button class="btn ghost" id="auth-logout">Sign Out</button>
      </div>`;
    return;
  }

  const isReg = authMode === "register";
  $("#auth-body").innerHTML = `${close}
    <h3>${isReg ? "Create Account" : "Sign In"}</h3>
    <p class="meta">${isReg ? "Register to place orders and track delivery status." : "Sign in to place orders and view your order history."}</p>
    <p class="note" id="auth-note" style="color:#c0392b"></p>
    <form id="auth-form">
      ${isReg ? `<label for="a-name">Full name</label><input class="f" id="a-name" required autocomplete="name">` : ""}
      <label for="a-email">Email address</label><input class="f" id="a-email" type="email" required autocomplete="email">
      ${isReg ? `<label for="a-phone">Mobile number</label><input class="f" id="a-phone" type="tel" required pattern="[6-9][0-9]{9}" maxlength="10" inputmode="numeric" placeholder="10-digit number">` : ""}
      <label for="a-pass">Password</label><input class="f" id="a-pass" type="password" required minlength="6" autocomplete="${isReg ? "new-password" : "current-password"}">
      <button class="btn wine" style="width:100%;margin-top:16px" type="submit">${isReg ? "Create Account" : "Sign In"}</button>
    </form>
    <p class="meta" style="margin-top:14px;text-align:center">
      ${isReg ? 'Already have an account? <button type="button" id="toggle-auth" style="background:none;border:0;color:var(--wine);font-weight:600;text-decoration:underline">Sign in</button>'
              : 'New to SugarBliss? <button type="button" id="toggle-auth" style="background:none;border:0;color:var(--wine);font-weight:600;text-decoration:underline">Create an account</button>'}
    </p>`;
}

function openAuthModal(forCheckout = false) {
  pendingCheckout = forCheckout;
  renderAuthModal();
  $("#auth").showModal();
}

/* ---- Shop grid ---- */
function renderCats() {
  $("#cats").innerHTML = CATS.map(([k, l]) => `<button class="cat" data-cat="${k}" aria-pressed="${k === cat}">${l}</button>`).join("");
}
function renderGrid() {
  let list = PRODUCTS.filter(p => (cat === "all" || p.cat === cat) && p.name.toLowerCase().includes(query.toLowerCase()));
  if (sort === "lo") list.sort((a, b) => a.price - b.price);
  else if (sort === "hi") list.sort((a, b) => b.price - a.price);
  else list.sort((a, b) => b.reviews - a.reviews);
  if (!list.length) {
    $("#grid").innerHTML = `<div class="empty"><i class="fas fa-cookie-bite" style="font-size:40px;color:var(--wine)"></i><h3>No sweets match “${esc(query)}”</h3><p>Try a different word, or browse everything.</p><button class="btn ghost" data-reset>Show all sweets</button></div>`;
    return;
  }
  $("#grid").innerHTML = list.map((p, i) => {
    const left = p.stock - (cart[p.id] || 0), out = left <= 0;
    const imgs = getProductImages(p, 500);
    return `<article class="card rv" style="--d:${Math.min(i, 8) * .06}s">
      <button class="pic" data-view="${p.id}" aria-label="View ${esc(p.name)}">
        ${left <= 0 ? '<span class="tag out">Sold out</span>' : left <= 5 ? `<span class="tag">Only ${left} left</span>` : ""}
        <img src="${esc(imgs[0])}" alt="${esc(p.name)}" loading="lazy"><img src="${esc(imgs[1])}" alt="" loading="lazy">
      </button>
      <div class="info">
        <h3>${esc(p.name)}</h3>
        <div class="stars">${stars(p.rating)}<small>(${p.reviews})</small></div>
        <div class="meta">${esc(p.weight)}</div>
        <div class="foot"><span class="price">${inr(p.price)}</span>
          <button class="add" data-add="${p.id}" ${out ? "disabled" : ""}>${p.stock === 0 ? "Sold out" : out ? "In cart" : "Add"}</button></div>
      </div></article>`;
  }).join("");
  observe();
}

/* ---- Cart ---- */
function totals() {
  const sub = Object.entries(cart).reduce((s, [id, q]) => s + byId(+id).price * q, 0);
  const disc = promo?.pct ? sub * promo.pct : 0;
  const ship = !sub || promo?.ship || sub - disc >= FREE_ABOVE ? 0 : DELIVERY_FEE;
  return { sub, disc, ship, total: sub - disc + ship };
}
function renderCart() {
  const ids = Object.keys(cart), count = ids.reduce((n, id) => n + cart[id], 0);
  $("#count").textContent = count;
  $("#sub").textContent = inr(totals().sub);
  $("#items").innerHTML = ids.length ? ids.map(id => {
    const p = byId(+id), q = cart[id];
    const imgs = getProductImages(p, 500);
    return `<div class="line${+id === lastAdded ? " new" : ""}"><img src="${esc(imgs[0])}" alt=""><div><h4>${esc(p.name)}</h4><strong style="color:var(--wine)">${inr(p.price * q)}</strong>
      <div class="qty"><button data-dec="${id}" aria-label="Decrease">−</button><span>${q}</span><button data-inc="${id}" aria-label="Increase" ${q >= p.stock ? "disabled" : ""}>+</button><button class="rm" data-rm="${id}" aria-label="Remove ${esc(p.name)}"><i class="fas fa-trash"></i></button></div></div></div>`;
  }).join("") : `<p style="text-align:center;color:var(--muted);margin-top:40px">Your box is empty.<br>Add a few sweets to get started.</p>`;
  $("#checkout").disabled = !ids.length;
  store.set("sb_cart", cart); lastAdded = null;
}
function change(id, d) {
  const p = byId(id), q = (cart[id] || 0) + d;
  if (q > p.stock) return toast(`Only ${p.stock} available`);
  q <= 0 ? delete cart[id] : cart[id] = q;
  renderCart(); renderGrid(); if ($("#co").open) renderSummary();
  if (!Object.keys(cart).length && $("#co").open) $("#co").close();
}
function fly(id, from) {
  const img = from?.closest(".card")?.querySelector("img");
  if (!img || matchMedia("(prefers-reduced-motion:reduce)").matches) return;
  const a = img.getBoundingClientRect(), b = $("#open-cart").getBoundingClientRect();
  const el = document.createElement("img");
  el.src = img.src; el.className = "fly";
  el.style.left = a.left + a.width / 2 - 28 + "px"; el.style.top = a.top + a.height / 2 - 28 + "px";
  document.body.appendChild(el);
  requestAnimationFrame(() => {
    el.style.transform = `translate(${b.left + b.width / 2 - a.left - a.width / 2}px,${b.top + b.height / 2 - a.top - a.height / 2}px) scale(.2)`;
    el.style.opacity = ".2";
  });
  setTimeout(() => el.remove(), 800);
}
function addToCart(id, from) {
  lastAdded = id; fly(id, from);
  change(id, 1); toast(`${byId(id).name} added`);
  const b = $("#count"); b.classList.remove("pop"); void b.offsetWidth; b.classList.add("pop");
}
function drawer(open) {
  $("#drawer").classList.toggle("on", open); $("#scrim").classList.toggle("on", open);
  $("#drawer").setAttribute("aria-hidden", !open);
  (open ? $("#close-cart") : $("#open-cart")).focus();
}

/* ---- Product dialog ---- */
function showProduct(id) {
  const p = byId(id), left = p.stock - (cart[id] || 0);
  const imgs = getProductImages(p, 800);
  const thumbs = getProductImages(p, 500);
  $("#product-body").innerHTML = `<button class="x" data-close aria-label="Close"><i class="fas fa-times"></i></button>
    <img class="big" src="${esc(imgs[0])}" alt="${esc(p.name)}">
    <div class="thumbs">${imgs.map((src, i) => `<button class="th" data-thumb="${esc(src)}" aria-label="Photo ${i + 1}"><img src="${esc(thumbs[i] || src)}" alt=""></button>`).join("")}</div>
    <h3>${esc(p.name)}</h3><div class="stars">${stars(p.rating)}<small>(${p.reviews} reviews)</small></div>
    <div class="box"><p>${esc(p.desc)}</p><p class="meta" style="margin-top:6px">${esc(p.weight)} · ${left > 0 ? left + " in stock" : "Out of stock"}</p></div>
    <div style="display:flex;justify-content:space-between;align-items:center"><span class="price" style="font-size:26px">${inr(p.price)}</span>
    <button class="btn wine" data-add="${p.id}" data-close ${left <= 0 ? "disabled" : ""}>${left > 0 ? "Add to box" : "Unavailable"}</button></div>`;
  $("#product").showModal();
}

/* ---- Checkout ---- */
function openCheckoutModal() {
  if (!currentUser) {
    toast("Please sign in to checkout.");
    openAuthModal(true);
    return;
  }
  promo = null;
  $("#promo").value = "";
  $("#promo-note").textContent = "";
  $("#name").value = currentUser.name || "";
  if (currentUser.phone) $("#phone").value = currentUser.phone;

  const paySelect = $("#pay-method");
  if (paySelect) {
    const upiOpt = paySelect.querySelector('option[value="UPI"]');
    if (upiOpt) upiOpt.disabled = !CONFIG.upiEnabled;
    if (!CONFIG.upiEnabled) paySelect.value = "COD";
  }

  renderSummary();
  $("#co").showModal();
}

function renderSummary() {
  const t = totals();
  $("#summary").innerHTML = Object.entries(cart).map(([id, q]) => `<div class="row"><span>${esc(byId(+id).name)} × ${q}</span><span>${inr(byId(+id).price * q)}</span></div>`).join("") +
    `<div class="row" style="margin-top:8px"><span>Subtotal</span><span>${inr(t.sub)}</span></div>` +
    (t.disc ? `<div class="row" style="color:var(--green)"><span>Discount</span><span>−${inr(t.disc)}</span></div>` : "") +
    `<div class="row"><span>Delivery</span><span>${t.ship ? inr(t.ship) : "Free"}</span></div>` +
    `<div class="row total"><span>Total to pay</span><span style="color:var(--wine)">${inr(t.total)}</span></div>`;
}
function applyPromo() {
  const code = $("#promo").value.trim().toUpperCase(), note = $("#promo-note");
  if (!code) { note.textContent = "Enter a promo code first."; note.style.color = "var(--muted)"; return; }
  promo = PROMOS[code] || null;
  note.textContent = promo ? (promo.ship ? "Free delivery applied." : "20% discount applied.") : "That code isn’t valid. Try SWEET20 or FREESHIP.";
  note.style.color = promo ? "var(--green)" : "#c0392b";
  renderSummary(); renderCart();
}
async function placeOrder(e) {
  e.preventDefault();
  const submitBtn = $("#form button[type=submit]");
  submitBtn.disabled = true;
  submitBtn.textContent = "Placing order…";

  const payMethod = $("#pay-method")?.value || "COD";
  const payload = {
    name: $("#name").value,
    phone: $("#phone").value,
    addr: $("#addr").value,
    city: $("#city").value,
    pin: $("#pin").value,
    promo: $("#promo").value.trim().toUpperCase(),
    payment_method: payMethod,
    items: Object.entries(cart).map(([pid, q]) => ({ product_id: +pid, quantity: q })),
  };

  try {
    const res = await api("/api/orders", { method: "POST", body: JSON.stringify(payload) });
    const order = res.order;
    if (Array.isArray(res.products)) PRODUCTS = res.products;

    const msg = `New order ${order.id}\n${order.items.join("\n")}\nTotal (${order.payment_method}): ${inr(order.total)}\n\nName: ${order.name}\nPhone: ${order.phone}\nAddress: ${order.address}`;
    const wa = `https://wa.me/${CONFIG.whatsappNumber}?text=${encodeURIComponent(msg)}`;

    $("#co").close();
    $("#thanks-body").innerHTML = `<div class="ok"><i class="fas fa-circle-check"></i></div><h3>Order placed</h3>
      <p style="margin:8px 0">Your order number is <strong>${esc(order.id)}</strong>.<br>Please pay <strong>${inr(order.total)}</strong> via <strong>${esc(order.payment_method)}</strong> on delivery.</p>
      <p class="meta">Status: <strong>${esc(order.status)}</strong> · Send details on WhatsApp for quick confirmation.</p>
      <a class="btn" href="${wa}" target="_blank" rel="noopener">Confirm on WhatsApp</a><button class="btn ghost" data-close>Continue shopping</button>`;
    $("#thanks").showModal();

    cart = {}; promo = null; $("#form").reset(); $("#city").value = "Bhimavaram"; $("#promo").value = "";
    renderCart(); renderGrid();
  } catch (err) {
    toast(err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Place order";
  }
}

/* ---- My Orders (Server-backed) ---- */
async function renderOrders() {
  const close = '<button class="x" data-close aria-label="Close orders"><i class="fas fa-times"></i></button>';
  if (!currentUser) {
    $("#orders-body").innerHTML = `${close}<h3>My orders</h3><p class="meta" style="margin:10px 0 16px">Sign in to view your saved orders and track delivery status.</p><button class="btn wine" id="orders-signin">Sign In / Register</button>`;
    return;
  }
  $("#orders-body").innerHTML = `${close}<h3>My orders</h3><p class="meta">Loading your orders…</p>`;
  try {
    const res = await api("/api/orders");
    const orders = res.orders || [];
    if (!orders.length) {
      $("#orders-body").innerHTML = `${close}<h3>My orders</h3><p class="meta">No past orders yet.</p>`;
      return;
    }
    $("#orders-body").innerHTML = `${close}<h3>My orders</h3>${orders.map(order => {
      const date = new Date(order.date);
      const dateLabel = Number.isNaN(date.getTime()) ? "Date unavailable" : date.toLocaleString();
      return `<div class="box">
        <div class="row"><strong>${esc(order.id)}</strong><span class="tag" style="position:static">${esc(order.status)}</span></div>
        <p class="meta" style="margin-bottom:6px">${esc(dateLabel)} · ${esc(order.payment_method)} (${esc(order.payment_status)})</p>
        <p>${order.items.map(item => esc(item)).join("<br>")}</p>
        <div class="row total"><span>Total</span><span>${inr(order.total)}</span></div>
      </div>`;
    }).join("")}`;
  } catch (err) {
    $("#orders-body").innerHTML = `${close}<h3>My orders</h3><p class="meta">${esc(err.message)}</p>`;
  }
}

/* ---- Events ---- */
document.addEventListener("click", async e => {
  const t = e.target.closest("button,.cat");
  if (!t) return;
  const d = t.dataset;
  if (d.cat) { cat = d.cat; renderCats(); renderGrid(); }
  if (d.add) addToCart(+d.add, t);
  if (d.view) showProduct(+d.view);
  if (d.thumb) { const b = $("#product-body .big"); b.style.opacity = 0; setTimeout(() => { b.src = d.thumb; b.style.opacity = 1; }, 180); }
  if (d.theme) setTheme(d.theme);
  if (d.inc) change(+d.inc, 1);
  if (d.dec) change(+d.dec, -1);
  if (d.rm) change(+d.rm, -cart[d.rm]);
  if (d.reset !== undefined) { query = ""; cat = "all"; $("#q").value = ""; renderCats(); renderGrid(); }
  if (d.close !== undefined) t.closest("dialog")?.close();

  if (t.id === "toggle-auth") { authMode = authMode === "login" ? "register" : "login"; renderAuthModal(); }
  if (t.id === "orders-signin") { $("#orders").close(); openAuthModal(false); }
  if (t.id === "auth-view-orders") { $("#auth").close(); renderOrders(); $("#orders").showModal(); }
  if (t.id === "auth-logout") {
    await api("/api/auth/logout", { method: "POST" }).catch(() => {});
    currentUser = null;
    updateAuthButton();
    $("#auth").close();
    toast("Signed out");
  }
});

document.addEventListener("submit", async e => {
  if (e.target.id === "form") { placeOrder(e); return; }
  if (e.target.id !== "auth-form") return;
  e.preventDefault();
  const note = $("#auth-note");
  note.textContent = "";
  const isReg = authMode === "register";
  const body = isReg
    ? { name: $("#a-name").value, email: $("#a-email").value, phone: $("#a-phone").value, password: $("#a-pass").value }
    : { email: $("#a-email").value, password: $("#a-pass").value };

  try {
    const res = await api(isReg ? "/api/auth/register" : "/api/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    });
    currentUser = res.user;
    updateAuthButton();
    $("#auth").close();
    toast(`Welcome, ${currentUser.name}!`);
    if (pendingCheckout) {
      pendingCheckout = false;
      openCheckoutModal();
    }
  } catch (err) {
    note.textContent = err.message;
  }
});

document.querySelectorAll("dialog").forEach(dl => dl.addEventListener("click", e => { if (e.target === dl) dl.close(); }));
$("#q").addEventListener("input", e => { query = e.target.value.trim(); renderGrid(); });
$("#sort").addEventListener("change", e => { sort = e.target.value; renderGrid(); });
$("#open-auth").onclick = () => openAuthModal(false);
$("#open-cart").onclick = () => drawer(true);
$("#open-orders").onclick = () => { renderOrders(); $("#orders").showModal(); };
$("#close-cart").onclick = $("#scrim").onclick = () => drawer(false);
document.addEventListener("keydown", e => { if (e.key === "Escape" && $("#drawer").classList.contains("on")) drawer(false); });
$("#checkout").onclick = () => { drawer(false); openCheckoutModal(); };
$("#apply").onclick = applyPromo;
const whatsappUrl = `https://wa.me/${CONFIG.whatsappNumber}`;
$("#wa-link").href = whatsappUrl;
$("#hamper").href = `${whatsappUrl}?text=${encodeURIComponent("Hi! I'd like a custom hamper quote. Please share available options and pricing.")}`;
$("#ig-link").href = CONFIG.instagramUrl;
$("#fb-link").href = CONFIG.facebookUrl;

const io = "IntersectionObserver" in window ? new IntersectionObserver(es => es.forEach(en => {
  if (en.isIntersecting) {
    en.target.classList.add("in");
    if (en.target.classList.contains("card")) en.target.classList.add("done");
    io.unobserve(en.target);
  }
}), { threshold: .12 }) : null;
function observe() {
  document.querySelectorAll(".rv:not(.in)").forEach(el => {
    if (io) io.observe(el);
    else {
      el.classList.add("in");
      if (el.classList.contains("card")) el.classList.add("done");
    }
  });
}
addEventListener("scroll", () => {
  document.querySelector("header").classList.toggle("scrolled", scrollY > 20);
  $("#prog").style.width = scrollY / Math.max(1, document.documentElement.scrollHeight - innerHeight) * 100 + "%";
}, { passive: true });

/* theme switcher */
function setTheme(n) {
  document.documentElement.dataset.theme = n;
  try { localStorage.setItem("sb_theme", n); } catch {}
  document.querySelectorAll(".sw").forEach(b => b.setAttribute("aria-pressed", b.dataset.theme === n));
  $("#tmenu").classList.remove("on"); $("#tbtn").setAttribute("aria-expanded", "false");
}
$("#tbtn").onclick = () => { const on = $("#tmenu").classList.toggle("on"); $("#tbtn").setAttribute("aria-expanded", on); };
document.addEventListener("click", e => { if (!e.target.closest(".themes")) $("#tmenu").classList.remove("on"); });
setTheme(document.documentElement.dataset.theme);

/* hero sparks */
for (let i = 0; i < 16; i++) {
  const el = document.createElement("span"), z = 3 + Math.random() * 5;
  el.className = "spark"; el.style.cssText = `left:${Math.random() * 100}%;width:${z}px;height:${z}px;animation-duration:${6 + Math.random() * 7}s;animation-delay:${Math.random() * 8}s`;
  $("#sparks").appendChild(el);
}

/* card tilt */
const grid = $("#grid");
grid.addEventListener("mousemove", e => {
  const c = e.target.closest(".card"); if (!c || !c.classList.contains("in")) return;
  const r = c.getBoundingClientRect();
  c.style.setProperty("--ry", ((e.clientX - r.left) / r.width - .5) * 7 + "deg");
  c.style.setProperty("--rx", (.5 - (e.clientY - r.top) / r.height) * 7 + "deg");
});
grid.addEventListener("mouseout", e => { const c = e.target.closest(".card"); if (c && !c.contains(e.relatedTarget)) { c.style.setProperty("--rx", "0deg"); c.style.setProperty("--ry", "0deg"); } });

fetchCurrentUser();
renderCats(); renderGrid(); renderCart(); observe();