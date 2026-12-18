const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = n => Number(n || 0).toLocaleString('fr-FR') + ' FCFA';
const ROLES = {cashier:'Caissière', pharmacist:'Pharmacien', storekeeper:'Magasinier', customer_manager:'Gestionnaire clients', manager:'Gérant'};
const FLAGS = {expired:['Périmé','red'], near_expiry:['Péremption proche','orange'], out:['Rupture','red'], low:['Stock bas','orange']};
const badges = f => (f || []).map(x => `<span class="badge ${FLAGS[x][1]}">${FLAGS[x][0]}</span>`).join(' ') || '<span class="badge green">OK</span>';
let ME = null, current = 'dashboard';

async function api(path, opts = {}) {
  const r = await fetch('/api' + path, {headers:{'Content-Type':'application/json'}, credentials:'same-origin', ...opts, body: opts.body ? JSON.stringify(opts.body) : undefined});
  const data = await r.json().catch(() => ({}));
  if (!r.ok) { if (r.status === 401 && ME) location.reload(); throw new Error(data.error || 'Erreur ' + r.status); }
  return data;
}
function toast(msg, bad) { const t = $('#toast'); t.textContent = msg; t.className = 'show' + (bad ? ' bad' : ''); clearTimeout(t._t); t._t = setTimeout(() => t.className = '', 3200); }
function dialog(html) { const d = document.createElement('dialog'); d.innerHTML = html; document.body.append(d); d.addEventListener('close', () => d.remove()); d.showModal(); return d; }
const can = (...roles) => ME.role === 'manager' || roles.includes(ME.role);
const card = (t, v, s, c = '') => `<div class="card ${c}"><span>${t}</span><b>${v}</b><span>${s}</span></div>`;
const bars = rows => { const m = Math.max(...rows.map(r => r[1]), 1); return `<div class="bars">${rows.map(r => `<div><span>${esc(r[0])}</span><i style="width:${r[1] / m * 100}%"></i><span>${r[2] ?? fmt(r[1])}</span></div>`).join('')}</div>`; };
const empty = (cols, msg) => `<tr><td colspan="${cols}" class="muted">${msg}</td></tr>`;

const MENU = [
  ['dashboard','Tableau de bord'], ['sales','Vente et caisse', ['cashier']], ['medicines','Médicaments', ['cashier','pharmacist','storekeeper']],
  ['stock','Stocks', ['storekeeper','pharmacist']], ['customers','Clients', ['customer_manager']], ['reports','Rapports', ['pharmacist']], ['users','Utilisateurs', []]];

function showApp() {
  $('#login').hidden = true; $('#app').hidden = false;
  $('#who').innerHTML = `${esc(ME.name)}<br>${ROLES[ME.role]}`;
  $('#nav').innerHTML = MENU.filter(m => !m[2] || can(...m[2])).map(m => `<button data-p="${m[0]}">${m[1]}</button>`).join('');
  go('dashboard');
}
function go(p) {
  current = p; document.querySelectorAll('#nav button').forEach(b => b.classList.toggle('on', b.dataset.p === p));
  const v = $('#view'); v.onclick = null; v.innerHTML = '<p class="muted">Chargement…</p>';
  pages[p](v).catch(e => v.innerHTML = `<p class="error">${esc(e.message)}</p>`);
}
$('#nav').onclick = e => e.target.dataset.p && go(e.target.dataset.p);
$('#logout').onclick = async () => { await api('/logout', {method:'POST'}); location.reload(); };
$('#loginForm').onsubmit = async e => {
  e.preventDefault(); $('#loginError').textContent = '';
  try { ME = (await api('/login', {method:'POST', body:Object.fromEntries(new FormData(e.target))})).user; showApp(); }
  catch (er) { $('#loginError').textContent = er.message; }
};
$('#demo').innerHTML = [['caissiere','caisse123'],['pharmacien','pharma123'],['magasinier','stock123'],['clients','clients123'],['gerant','gerant123']]
  .map(([u, p]) => `<tr data-u="${u}" data-p="${p}"><td>${u}</td><td>${p}</td></tr>`).join('');
$('#demo').onclick = e => { const tr = e.target.closest('tr'); if (tr) { $('[name=username]').value = tr.dataset.u; $('[name=password]').value = tr.dataset.p; } };

const pages = {};
pages.dashboard = async v => {
  const d = await api('/dashboard');
  v.innerHTML = `<div class="banner"><h2>Bonjour, ${esc(ME.name)}</h2><p>Voici l’état de la pharmacie aujourd’hui.</p></div><div class="cards">
    ${card('Ventes du jour', fmt(d.sales_today.total), d.sales_today.count + ' vente(s)')}
    ${card('Médicaments référencés', d.medicines_count, 'références actives')}
    ${card('Stock bas / ruptures', d.low_count + ' / ' + d.out_count, 'à réapprovisionner', 'orange')}
    ${card('Périmés / proches de la péremption', d.expired_count + ' / ' + d.near_count, 'à retirer ou surveiller', 'red')}</div>
    <div class="grid2"><section class="panel"><h3>Ventes des 7 derniers jours</h3>${bars(d.last7.map(x => [x.date.slice(5), x.total]))}</section>
    <section class="panel"><h3>Médicaments les plus vendus (30 jours)</h3><table><tr><th>Médicament</th><th class="num">Qté</th><th class="num">CA</th></tr>
    ${d.top.map(t => `<tr><td>${esc(t.name)}</td><td class="num">${t.quantity}</td><td class="num">${fmt(t.revenue)}</td></tr>`).join('') || empty(3, 'Aucune vente pour le moment.')}</table></section></div>`;
};

pages.medicines = async v => {
  const edit = can('pharmacist');
  v.innerHTML = `<h2>Médicaments</h2><div class="bar"><input type="search" id="q" placeholder="Rechercher par nom, code ou principe actif">
    <select id="st"><option value="">Tous les états</option>${Object.entries(FLAGS).map(([k, f]) => `<option value="${k}">${f[0]}</option>`).join('')}</select>
    ${edit ? '<button class="primary" id="add">Ajouter un médicament</button>' : ''}</div><section class="panel"><table id="tb"></table></section>`;
  let list = [];
  const load = async () => {
    list = (await api(`/medicines?q=${encodeURIComponent($('#q').value)}&status=${$('#st').value}`)).items;
    $('#tb').innerHTML = `<tr><th>Code</th><th>Nom</th><th>Principe actif</th><th>Dosage</th><th>Forme</th><th class="num">Prix</th><th class="num">Stock</th><th>Péremption</th><th>État</th>${edit ? '<th></th>' : ''}</tr>` +
      (list.map(m => `<tr><td>${esc(m.code)}</td><td>${esc(m.name)}</td><td>${esc(m.active_ingredient)}</td><td>${esc(m.dosage)}</td><td>${esc(m.form)}</td><td class="num">${fmt(m.price)}</td><td class="num">${m.stock}</td><td>${esc(m.expiry_date || '—')}</td><td>${badges(m.flags)}</td>${edit ? `<td><button data-e="${m.id}">Modifier</button></td>` : ''}</tr>`).join('') || empty(10, 'Aucun médicament ne correspond à la recherche.'));
  };
  const form = m => {
    const d = dialog(`<form><h3>${m ? 'Modifier' : 'Ajouter'} un médicament</h3>
      <div class="row2"><label>Code<input name="code" required value="${esc(m?.code)}"></label><label>Nom<input name="name" required value="${esc(m?.name)}"></label></div>
      <div class="row2"><label>Principe actif<input name="active_ingredient" value="${esc(m?.active_ingredient)}"></label><label>Dosage<input name="dosage" value="${esc(m?.dosage)}"></label></div>
      <div class="row2"><label>Forme<select name="form">${['Comprimé','Gélule','Sirop','Injectable','Pommade','Poudre','Suppositoire'].map(f => `<option ${m?.form === f ? 'selected' : ''}>${f}</option>`).join('')}</select></label><label>Prix (FCFA)<input name="price" type="number" min="0" required value="${m?.price ?? ''}"></label></div>
      <div class="row2">${m ? '' : '<label>Stock initial<input name="stock" type="number" min="0" value="0"></label>'}<label>Seuil minimal<input name="min_stock" type="number" min="0" value="${m?.min_stock ?? 10}"></label></div>
      <label>Date de péremption<input name="expiry_date" type="date" value="${esc(m?.expiry_date)}"></label><p class="error"></p>
      <div class="bar"><button class="primary">Enregistrer</button><button type="button" value="x">Annuler</button></div></form>`);
    d.querySelector('[value=x]').onclick = () => d.close();
    d.querySelector('form').onsubmit = async e => { e.preventDefault();
      try { await api(m ? '/medicines/' + m.id : '/medicines', {method: m ? 'PUT' : 'POST', body: Object.fromEntries(new FormData(e.target))}); d.close(); toast('Médicament enregistré.'); load(); }
      catch (er) { d.querySelector('.error').textContent = er.message; } };
  };
  $('#q').oninput = load; $('#st').onchange = load;
  if (edit) { $('#add').onclick = () => form(); $('#tb').onclick = e => { const id = e.target.dataset.e; if (id) form(list.find(m => m.id == id)); }; }
  load();
};

pages.stock = async v => {
  const wr = can('storekeeper');
  const [meds, sup, mov] = await Promise.all([api('/medicines'), api('/suppliers'), api('/movements')]);
  v.innerHTML = `<h2>Gestion des stocks</h2>
    ${wr ? `<section class="panel"><h3>Enregistrer un mouvement</h3><form id="mv" class="bar">
      <label>Médicament<select name="medicine_id">${meds.items.map(m => `<option value="${m.id}">${esc(m.name)} (stock ${m.stock})</option>`).join('')}</select></label>
      <label>Type<select name="type"><option value="IN">Entrée (livraison)</option><option value="OUT">Sortie (casse, retrait)</option></select></label>
      <label>Quantité<input name="quantity" type="number" min="1" required class="qty"></label>
      <label>Fournisseur<select name="supplier_id"><option value="">—</option>${sup.items.map(s => `<option value="${s.id}">${esc(s.name)}</option>`).join('')}</select></label>
      <label>Nouvelle péremption<input name="expiry_date" type="date"></label><label>Motif<input name="reason" placeholder="Livraison, casse…"></label>
      <button class="primary">Enregistrer</button></form><p class="error" id="mvErr"></p>
      <form id="fs" class="bar"><label>Nouveau fournisseur<input name="name" required></label><label>Téléphone<input name="phone"></label><button>Ajouter le fournisseur</button></form></section>` : ''}
    <div class="grid2"><section class="panel"><h3>Quantités disponibles</h3><table><tr><th>Médicament</th><th class="num">Stock</th><th class="num">Seuil</th><th>État</th></tr>
    ${meds.items.map(m => `<tr><td>${esc(m.name)}</td><td class="num">${m.stock}</td><td class="num">${m.min_stock}</td><td>${badges(m.flags.filter(f => f === 'low' || f === 'out'))}</td></tr>`).join('')}</table></section>
    <section class="panel"><h3>Historique des mouvements</h3><table><tr><th>Date</th><th>Médicament</th><th>Type</th><th class="num">Qté</th><th>Motif</th><th>Par</th></tr>
    ${mov.items.map(m => `<tr><td>${esc(m.created_at)}</td><td>${esc(m.medicine)}</td><td>${m.type === 'IN' ? '<span class="badge green">Entrée</span>' : '<span class="badge orange">Sortie</span>'}</td><td class="num">${m.quantity}</td><td>${esc(m.reason)}${m.supplier ? ' – ' + esc(m.supplier) : ''}</td><td>${esc(m.user)}</td></tr>`).join('') || empty(6, 'Aucun mouvement.')}</table></section></div>`;
  if (wr) {
    $('#mv').onsubmit = async e => { e.preventDefault(); try { await api('/movements', {method:'POST', body:Object.fromEntries(new FormData(e.target))}); toast('Mouvement enregistré.'); go('stock'); } catch (er) { $('#mvErr').textContent = er.message; } };
    $('#fs').onsubmit = async e => { e.preventDefault(); try { await api('/suppliers', {method:'POST', body:Object.fromEntries(new FormData(e.target))}); toast('Fournisseur ajouté.'); go('stock'); } catch (er) { toast(er.message, true); } };
  }
};

pages.sales = async v => {
  let cart = [], customers = (await api('/customers')).items;
  v.innerHTML = `<h2>Vente et encaissement</h2><div class="pos"><section class="panel"><h3>Rechercher un médicament</h3>
    <input type="search" id="q" placeholder="Nom ou code" autofocus><table id="res"></table></section>
    <section class="panel"><h3>Panier</h3><table id="cart"></table><p class="total" id="total"></p>
    <div class="bar"><label>Client (facultatif)<select id="cust"><option value="">Client de passage</option>${customers.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join('')}</select></label>
    <label>Montant reçu<input id="paid" type="number" min="0"></label><div>Monnaie à rendre : <b id="chg">—</b></div></div>
    <p class="error" id="err"></p><button class="primary" id="ok">Valider la vente</button></section></div>
    <section class="panel"><h3>Historique des ventes</h3><table id="hist"></table></section>`;
  const total = () => cart.reduce((s, l) => s + l.qty * l.price, 0);
  const draw = () => {
    $('#cart').innerHTML = `<tr><th>Médicament</th><th class="num">Prix</th><th>Qté</th><th class="num">Sous-total</th><th></th></tr>` +
      (cart.map((l, i) => `<tr><td>${esc(l.name)}</td><td class="num">${fmt(l.price)}</td><td><input class="qty" type="number" min="1" max="${l.stock}" value="${l.qty}" data-i="${i}"></td><td class="num">${fmt(l.qty * l.price)}</td><td><button class="danger" data-d="${i}">Retirer</button></td></tr>`).join('') || empty(5, 'Panier vide : recherchez un médicament puis ajoutez-le.'));
    $('#total').textContent = 'Total : ' + fmt(total()); calc();
  };
  const calc = () => { const p = parseInt($('#paid').value); $('#chg').textContent = isNaN(p) ? '—' : (p >= total() ? fmt(p - total()) : 'montant insuffisant'); };
  const search = async () => {
    const items = (await api('/medicines?q=' + encodeURIComponent($('#q').value))).items.slice(0, 8);
    $('#res').innerHTML = items.map(m => `<tr><td>${esc(m.name)}<br><span class="muted">${esc(m.code)} – stock ${m.stock}</span></td><td class="num">${fmt(m.price)}</td><td>${m.flags.includes('expired') ? '<span class="badge red">Périmé</span>' : m.stock ? `<button data-a="${m.id}">Ajouter</button>` : '<span class="badge red">Rupture</span>'}</td></tr>`).join('') || empty(3, 'Aucun résultat.');
    $('#res')._items = items;
  };
  const hist = async () => { const h = (await api('/sales')).items;
    $('#hist').innerHTML = `<tr><th>N°</th><th>Date</th><th>Client</th><th class="num">Articles</th><th class="num">Total</th><th>Caissier(ère)</th><th></th></tr>` +
      (h.map(s => `<tr><td>${s.id}</td><td>${esc(s.created_at)}</td><td>${esc(s.customer || 'Passage')}</td><td class="num">${s.articles}</td><td class="num">${fmt(s.total)}</td><td>${esc(s.cashier)}</td><td><button data-r="${s.id}">Reçu</button></td></tr>`).join('') || empty(7, 'Aucune vente enregistrée.')); };
  const receipt = s => { const d = dialog(`<div class="receipt"><h3>Reçu n°${s.id}</h3><p>PharmaGest – ${esc(s.created_at)}<br>Caissier(ère) : ${esc(s.cashier)}<br>Client : ${esc(s.customer || 'Passage')}</p>
    <table>${s.items.map(i => `<tr><td>${esc(i.name)}</td><td>${i.quantity} × ${i.unit_price}</td><td class="num">${i.quantity * i.unit_price}</td></tr>`).join('')}</table>
    <p><b>Total : ${fmt(s.total)}</b><br>Reçu : ${fmt(s.paid)}<br>Monnaie rendue : ${fmt(s.change_given)}</p></div><div class="bar"><button class="primary" id="pr">Imprimer</button><button id="cl">Fermer</button></div>`);
    d.querySelector('#pr').onclick = () => window.print(); d.querySelector('#cl').onclick = () => d.close(); };
  $('#q').oninput = search;
  $('#res').onclick = e => { const id = e.target.dataset.a; if (!id) return; const m = $('#res')._items.find(x => x.id == id);
    const l = cart.find(x => x.id == id); if (l) { if (l.qty < l.stock) l.qty++; else $('#err').textContent = `Stock maximal atteint pour ${m.name}.`; } else cart.push({id: m.id, name: m.name, price: m.price, stock: m.stock, qty: 1}); draw(); };
  $('#cart').onchange = e => { const i = e.target.dataset.i; if (i === undefined) return; const l = cart[i]; let q = parseInt(e.target.value);
    if (!(q >= 1)) q = 1; if (q > l.stock) { q = l.stock; $('#err').textContent = `Quantité limitée au stock disponible (${l.stock}).`; } l.qty = q; draw(); };
  $('#cart').onclick = e => { if (e.target.dataset.d !== undefined) { cart.splice(e.target.dataset.d, 1); draw(); } };
  $('#paid').oninput = calc;
  $('#hist').onclick = async e => { if (e.target.dataset.r) receipt((await api('/sales/' + e.target.dataset.r)).sale); };
  $('#ok').onclick = async () => { $('#err').textContent = '';
    try { const s = (await api('/sales', {method:'POST', body:{items: cart.map(l => ({medicine_id: l.id, quantity: l.qty})), customer_id: $('#cust').value || null, paid: $('#paid').value === '' ? null : parseInt($('#paid').value)}})).sale;
      cart = []; $('#paid').value = ''; draw(); search(); hist(); toast('Vente validée.'); receipt(s); }
    catch (er) { $('#err').textContent = er.message; search(); } };
  draw(); search(); hist();
};

pages.customers = async v => {
  const [st] = await Promise.all([api('/customers/stats')]);
  v.innerHTML = `<h2>Clients</h2><div class="cards">${card('Clients enregistrés', st.total, '')}${card('Panier moyen', fmt(st.average_basket), 'clients identifiés')}</div>
    <div class="bar"><input type="search" id="q" placeholder="Rechercher par nom ou téléphone"><button class="primary" id="add">Ajouter un client</button></div>
    <div class="grid2"><section class="panel"><table id="tb"></table></section><section class="panel"><h3>Meilleurs clients</h3><table><tr><th>Client</th><th class="num">Achats</th><th class="num">Dépenses</th></tr>
    ${st.top.map(t => `<tr><td>${esc(t.name)}</td><td class="num">${t.purchases}</td><td class="num">${fmt(t.spent)}</td></tr>`).join('') || empty(3, 'Pas encore d’achats.')}</table></section></div>`;
  let list = [];
  const load = async () => { list = (await api('/customers?q=' + encodeURIComponent($('#q').value))).items;
    $('#tb').innerHTML = `<tr><th>Nom</th><th>Téléphone</th><th>Adresse</th><th></th></tr>` + (list.map(c => `<tr><td>${esc(c.name)}</td><td>${esc(c.phone)}</td><td>${esc(c.address)}</td><td><button data-h="${c.id}">Achats</button> <button data-e="${c.id}">Modifier</button></td></tr>`).join('') || empty(4, 'Aucun client trouvé.')); };
  const form = c => { const d = dialog(`<form><h3>${c ? 'Modifier' : 'Ajouter'} un client</h3><label>Nom<input name="name" required value="${esc(c?.name)}"></label>
    <label>Téléphone<input name="phone" value="${esc(c?.phone)}"></label><label>Adresse<input name="address" value="${esc(c?.address)}"></label><p class="error"></p>
    <div class="bar"><button class="primary">Enregistrer</button><button type="button" value="x">Annuler</button></div></form>`);
    d.querySelector('[value=x]').onclick = () => d.close();
    d.querySelector('form').onsubmit = async e => { e.preventDefault(); try { await api(c ? '/customers/' + c.id : '/customers', {method: c ? 'PUT' : 'POST', body:Object.fromEntries(new FormData(e.target))}); d.close(); toast('Client enregistré.'); load(); }
      catch (er) { d.querySelector('.error').textContent = er.message; } }; };
  $('#q').oninput = load; $('#add').onclick = () => form();
  $('#tb').onclick = async e => { const t = e.target;
    if (t.dataset.e) form(list.find(c => c.id == t.dataset.e));
    if (t.dataset.h) { const c = list.find(x => x.id == t.dataset.h), h = (await api(`/customers/${c.id}/history`)).items;
      const d = dialog(`<h3>Achats de ${esc(c.name)}</h3><table><tr><th>N°</th><th>Date</th><th class="num">Total</th></tr>${h.map(s => `<tr><td>${s.id}</td><td>${esc(s.created_at)}</td><td class="num">${fmt(s.total)}</td></tr>`).join('') || empty(3, 'Aucun achat.')}</table><div class="bar"><button>Fermer</button></div>`);
      d.querySelector('button').onclick = () => d.close(); } };
  load();
};

pages.reports = async v => {
  v.innerHTML = `<h2>Rapports et statistiques</h2><div class="bar"><label>Période<select id="days"><option value="7">7 jours</option><option value="30" selected>30 jours</option><option value="90">90 jours</option></select></label></div><div id="rep"></div>`;
  const load = async () => { const r = await api('/reports?days=' + $('#days').value);
    const lst = (t, a) => `<section class="panel"><h3>${t} (${a.length})</h3><table>${a.map(m => `<tr><td>${esc(m.name)}</td><td class="num">${m.stock} en stock</td><td>${esc(m.expiry_date || '')}</td></tr>`).join('') || empty(3, 'Rien à signaler.')}</table></section>`;
    $('#rep').innerHTML = `<div class="cards">${card('Chiffre d’affaires', fmt(r.revenue), r.days + ' derniers jours')}${card('Nombre de ventes', r.sales_count, '')}${card('Valeur du stock', fmt(r.stock_value), 'au prix de vente')}</div>
      <div class="grid2"><section class="panel"><h3>Ventes par jour</h3>${bars(r.by_day.map(x => [x.date.slice(5), x.total]))}</section>
      <section class="panel"><h3>Top 5 des ventes</h3>${bars(r.top.map(t => [t.name.slice(0, 8), t.quantity, t.quantity + ' u.']))}</section></div>
      <div class="grid2">${lst('Ruptures', r.alerts.out)}${lst('Stock bas', r.alerts.low)}${lst('Périmés', r.alerts.expired)}${lst('Péremption proche (90 j)', r.alerts.near)}</div>`; };
  $('#days').onchange = load; load();
};

pages.users = async v => {
  const items = (await api('/users')).items;
  v.innerHTML = `<h2>Gestion des utilisateurs</h2><div class="bar"><button class="primary" id="add">Créer un compte</button></div><section class="panel"><table>
    <tr><th>Identifiant</th><th>Nom</th><th>Rôle</th><th>Statut</th><th></th></tr>${items.map(u => `<tr><td>${esc(u.username)}</td><td>${esc(u.full_name)}</td><td>${ROLES[u.role]}</td><td>${u.active ? '<span class="badge green">Actif</span>' : '<span class="badge red">Désactivé</span>'}</td><td><button data-e="${u.id}">Modifier</button></td></tr>`).join('')}</table></section>`;
  const roleSel = r => `<select name="role">${Object.entries(ROLES).map(([k, n]) => `<option value="${k}" ${k === r ? 'selected' : ''}>${n}</option>`).join('')}</select>`;
  const form = u => { const d = dialog(`<form><h3>${u ? 'Modifier ' + esc(u.username) : 'Créer un compte'}</h3>
    ${u ? '' : '<label>Identifiant<input name="username" required></label><label>Nom complet<input name="full_name" required></label>'}
    <label>Rôle${roleSel(u?.role)}</label>${u ? `<label>Statut<select name="active"><option value="1" ${u.active ? 'selected' : ''}>Actif</option><option value="" ${u.active ? '' : 'selected'}>Désactivé</option></select></label>` : ''}
    <label>${u ? 'Nouveau mot de passe (laisser vide pour ne pas changer)' : 'Mot de passe'}<input name="password" type="password" ${u ? '' : 'required'} minlength="6"></label><p class="error"></p>
    <div class="bar"><button class="primary">Enregistrer</button><button type="button" value="x">Annuler</button></div></form>`);
    d.querySelector('[value=x]').onclick = () => d.close();
    d.querySelector('form').onsubmit = async e => { e.preventDefault(); const b = Object.fromEntries(new FormData(e.target)); if (u) b.active = !!b.active;
      try { await api(u ? '/users/' + u.id : '/users', {method: u ? 'PUT' : 'POST', body: b}); d.close(); toast('Compte enregistré.'); go('users'); } catch (er) { d.querySelector('.error').textContent = er.message; } }; };
  $('#add').onclick = () => form(); v.onclick = e => { if (e.target.dataset.e) form(items.find(u => u.id == e.target.dataset.e)); };
};

(async () => { try { ME = (await api('/me')).user; showApp(); } catch { $('#login').hidden = false; } })();
