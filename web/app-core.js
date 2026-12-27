/* PlateWise web app, part 1: helpers, the gate, the driver app shell and the operator console shell. */
(function () {
  'use strict';
  var h = K.h;
  var PW = window.PW = {C: {}, O: {}};
  var I = K.registerIcon;
  I('grid', 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z');
  I('swap', 'M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7');
  I('alert', 'M12 3l10 18H2zM12 10v5M12 18h.01');
  I('bell', 'M6 17V11a6 6 0 0112 0v6l2 2H4zM10 21h4');
  I('clock', 'M12 21a9 9 0 100-18 9 9 0 000 18zM12 7v5l3 2');
  I('cog', 'M12 15a3 3 0 100-6 3 3 0 000 6zM19 12l2-1-2-4-2 1a7 7 0 00-2-1l-.5-2h-4L10 7a7 7 0 00-2 1L6 7 4 11l2 1a7 7 0 000 2l-2 1 2 4 2-1a7 7 0 002 1l.5 2h4l.5-2a7 7 0 002-1l2 1 2-4-2-1a7 7 0 000-2z');

  PW.user = function () { return parseInt(localStorage.getItem('pw_u') || '0', 10) || 0; };
  function qs(o) { return Object.keys(o).filter(function (k) { return o[k] !== '' && o[k] !== null && o[k] !== undefined && o[k] !== false; }).map(function (k) { return k + '=' + encodeURIComponent(o[k] === true ? 1 : o[k]); }).join('&'); }
  PW.get = function (path, params) { return K.api(path + '?' + qs(Object.assign({u: PW.user()}, params || {}))); };
  PW.post = function (path, body) { return K.api(path + '?' + qs({u: PW.user()}), body || {}); };
  PW.T = function (t) { return window.I18N && I18N.t ? I18N.t(t) : t; };
  PW.arg = function (i) { return decodeURIComponent((location.hash || '').replace(/^#\/?/, '').split('/')[i === undefined ? 2 : i] || ''); };
  PW.go = function (path) { location.hash = '#/' + path; };
  PW.done = function (msg) { if (msg) K.toast(msg); K.refresh(); };
  PW.me = null;
  function dd(s) { return new Date(String(s).length === 10 ? s + 'T00:00:00' : String(s).replace(' ', 'T').slice(0, 16)); }
  PW.stamp = function (s) { if (!s) return '-'; try { return dd(s).toLocaleString(K.locale(), {day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit'}); } catch (e) { return s; } };
  PW.day = function (s) { if (!s) return '-'; try { return dd(s).toLocaleDateString(K.locale(), {day: 'numeric', month: 'short', year: 'numeric'}); } catch (e) { return s; } };
  PW.time = function (s) { if (!s) return '-'; try { return dd(s).toLocaleTimeString(K.locale(), {hour: 'numeric', minute: '2-digit'}); } catch (e) { return s; } };
  PW.ago = function (s) {
    var m = Math.round((Date.now() - dd(s).getTime()) / 60000);
    if (isNaN(m)) return '';
    if (m < 1) return PW.T('just now');
    if (m < 60) return m + PW.T('m ago');
    if (m < 1440) return Math.round(m / 60) + PW.T('h ago');
    return Math.round(m / 1440) + PW.T('d ago');
  };
  PW.n = function (v, d) { return K.num(v === null || v === undefined ? 0 : v, {maximumFractionDigits: d === undefined ? 0 : d}); };
  PW.$ = function (v) { return K.money(v || 0); };
  PW.title = function (t, sub, right) { return h('div', {class: 'page-title'}, h('div', null, h('h1', null, t), sub ? h('p', null, sub) : null), right || null); };
  PW.kpi = function (label, value, note, color, cls) { return h('div', {class: 'kpi', style: {'--kc': color || 'var(--accent)'}}, h('small', null, label), h('b', null, value), note ? h('em', {class: cls || ''}, note) : null); };
  PW.empty = function (icon, title, text) { return h('div', {style: {textAlign: 'center', padding: '30px 16px'}}, h('div', {style: {color: 'var(--muted)'}}, K.icon(icon, 40)), h('h3', null, title), h('p', {class: 'muted'}, text || '')); };
  PW.tabs = function (items, value, onPick) {
    var box = h('div', {class: 'tabs'});
    items.forEach(function (it) { var b = h('button', {type: 'button', class: String(it[0]) === String(value) ? 'on' : '', onclick: function () { K.$$('button', box).forEach(function (x) { x.classList.remove('on'); }); b.classList.add('on'); onPick(it[0]); }}, it[1]); box.appendChild(b); });
    return box;
  };
  PW.chips = function (items, value, onPick) {
    var box = h('div', {class: 'chips'});
    items.forEach(function (it) { var b = h('button', {type: 'button', class: 'chip' + (String(it[0]) === String(value) ? ' on' : ''), onclick: function () { K.$$('button', box).forEach(function (x) { x.classList.remove('on'); }); b.classList.add('on'); onPick(it[0]); }}, it[1]); box.appendChild(b); });
    return box;
  };
  PW.barRows = function (rows, color) {
    rows = rows.map(function (r) { return Array.isArray(r) ? {label: r[0], value: r[1]} : r; });
    var max = Math.max.apply(null, rows.map(function (r) { return r.value; }).concat([1]));
    return h('div', null, rows.map(function (r) { return h('div', {class: 'bar-row'}, h('span', {title: r.label}, r.label), h('div', {class: 'track'}, h('i', {style: {width: (100 * r.value / max) + '%', background: r.color || color || 'var(--accent)'}})), h('b', null, PW.n(r.value))); }));
  };
  PW.stamp = PW.stamp || function (s) { return s; };
  PW.TAGCOL = {breakfast: '#E0A100', lunch: '#4FA8A0', dinner: '#D10505', snack: '#8E5BD6'};
  PW.CUISINE = {Italian: '#C0392B', Chinese: '#D10505', Mexican: '#E16120', Indian: '#B56800', Thai: '#3A9691', Japanese: '#8E5BD6', Greek: '#2D8FDD', 'Middle Eastern': '#B07A1A', French: '#5C6BC0', American: '#6D4C41', Spanish: '#C2410C', Home: '#5EBD21'};
  PW.pic = function (r) { return {'--pc': PW.CUISINE[r.cuisine] || '#5EBD21'}; };

  /* One licence-free Pexels photograph per dish, keyed by recipe title; see CREDITS.md. */
  PW.PHOTO = {
    "Apple and almond snack plate": 'img/dish/snack-plate.jpg',
    "Avocado smoothie bowl": 'img/dish/smoothie-avocado.jpg',
    "Avocado toast with egg": 'img/dish/avocado-toast.jpg',
    "Banana peanut butter smoothie": 'img/dish/smoothie-glass.jpg',
    "Banana smoothie bowl": 'img/dish/smoothie-banana.jpg',
    "Beef and broccoli stir fry": 'img/dish/stirfry-beef.jpg',
    "Beef strips grain bowl": 'img/dish/bowl-chicken.jpg',
    "Beef strips stir fry with rice": 'img/dish/stirfry-beef.jpg',
    "Bell pepper omelette": 'img/dish/omelette-pepper.jpg',
    "Bell pepper quesadilla": 'img/dish/quesadilla-veg.jpg',
    "Black bean burrito bowl": 'img/dish/burrito-bowl.jpg',
    "Black beans quesadilla": 'img/dish/quesadilla-veg.jpg',
    "Black beans tacos": 'img/dish/tacos-veg.jpg',
    "Blueberries smoothie bowl": 'img/dish/smoothie-blueberry.jpg',
    "Broccoli soup": 'img/dish/soup-vegetable.jpg',
    "Caprese ciabatta melt": 'img/dish/melt-caprese.jpg',
    "Cauliflower curry": 'img/dish/curry-cauliflower.jpg',
    "Cauliflower soup": 'img/dish/soup-vegetable.jpg',
    "Cheddar omelette": 'img/dish/omelette-cheese.jpg',
    "Cherry tomatoes omelette": 'img/dish/omelette-tomato.jpg',
    "Chicken Caesar-style wrap": 'img/dish/wrap.jpg',
    "Chicken breast grain bowl": 'img/dish/bowl-chicken.jpg',
    "Chicken breast quesadilla": 'img/dish/quesadilla-chicken.jpg',
    "Chicken breast soup": 'img/dish/soup-chicken.jpg',
    "Chicken breast stir fry with rice": 'img/dish/stirfry-chicken.jpg',
    "Chicken fajita tray bake": 'img/dish/pan-chicken.jpg',
    "Chicken thigh curry": 'img/dish/curry-chicken.jpg',
    "Chicken thigh tacos": 'img/dish/tacos-beef.jpg',
    "Chicken tikka masala": 'img/dish/curry-chicken.jpg',
    "Chickpea and spinach stew": 'img/dish/curry-chickpea.jpg',
    "Chickpea and tahini bowl": 'img/dish/bowl-veg.jpg',
    "Chickpeas curry": 'img/dish/curry-chickpea.jpg',
    "Chickpeas grain bowl": 'img/dish/bowl-veg.jpg',
    "Cod with lemon potatoes": 'img/dish/pan-salmon.jpg',
    "Creamy Bacon pasta": 'img/dish/pasta-creamy.jpg',
    "Creamy Chicken breast pasta": 'img/dish/pasta-creamy.jpg',
    "Creamy Mushrooms pasta": 'img/dish/pasta-creamy.jpg',
    "Creamy Salmon fillet pasta": 'img/dish/pasta-creamy.jpg',
    "Creamy Spinach pasta": 'img/dish/pasta-creamy2.jpg',
    "Egg fried rice": 'img/dish/fried-rice.jpg',
    "Eggplant parmigiana": 'img/dish/parmigiana.jpg',
    "Falafel pita": 'img/dish/falafel-pita.jpg',
    "Frozen berries smoothie bowl": 'img/dish/smoothie-berry.jpg',
    "Greek salad bowl": 'img/dish/salad-greek.jpg',
    "Greek yogurt parfait": 'img/dish/parfait.jpg',
    "Hummus and veggie sticks": 'img/dish/hummus.jpg',
    "Lamb kofta with couscous": 'img/dish/kofta.jpg',
    "Lamb mince curry": 'img/dish/curry-lamb.jpg',
    "Lentil soup": 'img/dish/soup-lentil.jpg',
    "Margherita flatbread pizza": 'img/dish/flatbread.jpg',
    "Minced beef tacos": 'img/dish/tacos-beef.jpg',
    "Mushroom risotto": 'img/dish/risotto.jpg',
    "Mushrooms omelette": 'img/dish/omelette-mushroom.jpg',
    "Mushrooms quesadilla": 'img/dish/quesadilla-veg.jpg',
    "Mushrooms soup": 'img/dish/soup-vegetable.jpg',
    "Overnight oats with berries": 'img/dish/oats-berries.jpg',
    "Pasta alla Norma": 'img/dish/pasta-tomato.jpg',
    "Peanut butter banana bites": 'img/dish/snack-bites.jpg',
    "Salmon fillet grain bowl": 'img/dish/bowl-salmon.jpg',
    "Salmon with roasted vegetables": 'img/dish/pan-salmon.jpg',
    "Shakshuka": 'img/dish/shakshuka.jpg',
    "Sheet pan Cauliflower and vegetables": 'img/dish/pan-veg.jpg',
    "Sheet pan Chicken thigh and vegetables": 'img/dish/pan-chicken.jpg',
    "Sheet pan Salmon fillet and vegetables": 'img/dish/pan-salmon.jpg',
    "Sheet pan Shrimp and vegetables": 'img/dish/pan-shrimp.jpg',
    "Sheet pan Sweet potato and vegetables": 'img/dish/pan-veg.jpg',
    "Shrimp garlic noodles": 'img/dish/noodles-shrimp.jpg',
    "Shrimp stir fry with rice": 'img/dish/stirfry-veg.jpg',
    "Spaghetti bolognese": 'img/dish/pasta-bolognese.jpg',
    "Spiced apple porridge": 'img/dish/porridge-apple.jpg',
    "Spiced roasted chickpeas": 'img/dish/roasted-chickpeas.jpg',
    "Spinach omelette": 'img/dish/omelette-spinach.jpg',
    "Spinach quesadilla": 'img/dish/quesadilla-veg.jpg',
    "Strawberries smoothie bowl": 'img/dish/smoothie-strawberry.jpg',
    "Sweet potato chili": 'img/dish/chili.jpg',
    "Sweet potato soup": 'img/dish/soup-vegetable.jpg',
    "Teriyaki chicken rice bowl": 'img/dish/bowl-chicken.jpg',
    "Tofu curry": 'img/dish/curry-chickpea.jpg',
    "Tofu grain bowl": 'img/dish/bowl-veg.jpg',
    "Tofu stir fry with rice": 'img/dish/stirfry-tofu.jpg',
    "Tofu tacos": 'img/dish/tacos-veg.jpg',
    "Tuna pasta salad": 'img/dish/pasta-salad.jpg',
    "Turkey burger": 'img/dish/burger.jpg',
    "Turkey mince stir fry with rice": 'img/dish/stirfry-veg.jpg',
    "Turkey mince tacos": 'img/dish/tacos-beef.jpg',
    "Vegan tofu scramble": 'img/dish/stirfry-tofu.jpg',
    "Vegetable coconut curry": 'img/dish/curry-chickpea.jpg',
    "Veggie scramble on toast": 'img/dish/scramble-toast.jpg',
    "Yogurt berry bark": 'img/dish/yogurt-bark.jpg'
  };
  /* Cuisine photographs stay as the fallback for a recipe with no dish photograph. */
PW.CUISINE_PHOTO = {'Home': 'img/cuisine/home.jpg', 'Mexican': 'img/cuisine/mexican.jpg', 'Italian': 'img/cuisine/italian.jpg', 'Chinese': 'img/cuisine/chinese.jpg',
    'Middle Eastern': 'img/cuisine/middle-eastern.jpg', 'Indian': 'img/cuisine/indian.jpg', 'French': 'img/cuisine/french.jpg', 'Greek': 'img/cuisine/greek.jpg',
    'American': 'img/cuisine/american.jpg', 'Thai': 'img/cuisine/thai.jpg', 'Spanish': 'img/cuisine/spanish.jpg', 'Japanese': 'img/cuisine/japanese.jpg'};
  PW.photo = function (r) { return (r && (PW.PHOTO[r.title] || PW.CUISINE_PHOTO[r.cuisine])) || ''; };
  PW.stars = function (v) { var n = Math.round(v || 0); return h('span', {class: 'stars', title: v ? String(v) : ''}, '\u2605\u2605\u2605\u2605\u2605'.slice(0, n) + '\u2606\u2606\u2606\u2606\u2606'.slice(0, 5 - n)); };
  PW.state = function (s) { return h('span', {class: 'st st-' + s}, PW.T({published: 'Published', pending: 'In review', draft: 'Draft', hidden: 'Hidden', locked: 'Locked', done: 'Done', open: 'Open', active: 'Active'}[s] || s)); };
  PW.macros = function (n, goals) {
    var rows = [['Protein', 'protein', 'var(--protein)'], ['Carbs', 'carbs', 'var(--carbs)'], ['Fat', 'fat', 'var(--fat)']];
    return h('div', null, rows.map(function (r) {
      var g = goals ? goals[r[1]] : 0, v = n[r[1]] || 0, pct = g ? Math.min(100, 100 * v / g) : Math.min(100, v * 1.2);
      return h('div', {class: 'macro'}, h('span', null, PW.T(r[0])), h('div', {class: 'track'}, h('i', {style: {width: pct + '%', background: r[2]}})), h('b', null, PW.n(v) + (g ? ' / ' + g : '') + ' g'));
    }));
  };
  PW.ring = function (value, goal, label) {
    var pct = goal ? Math.min(100, 100 * value / goal) : 0, c = 2 * Math.PI * 58;
    var s = K.svg('svg', {viewBox: '0 0 140 140'});
    s.appendChild(K.svg('circle', {cx: 70, cy: 70, r: 58, fill: 'none', stroke: 'var(--head)', 'stroke-width': 14}));
    s.appendChild(K.svg('circle', {cx: 70, cy: 70, r: 58, fill: 'none', stroke: value > goal * 1.1 ? 'var(--red)' : 'var(--accent)', 'stroke-width': 14, 'stroke-linecap': 'round', 'stroke-dasharray': (c * pct / 100) + ' ' + c, transform: 'rotate(-90 70 70)'}));
    return h('div', {class: 'ring'}, s, h('div', {class: 'mid'}, h('div', null, h('b', null, PW.n(value)), h('small', null, label || (PW.T('of') + ' ' + PW.n(goal) + ' kcal')))));
  };
  PW.recipeCard = function (r, o) {
    o = o || {};
    var open = function () { PW.go('c/recipe/' + r.id); };
    var fav = h('button', {class: 'fav', type: 'button', title: PW.T('Favourite'), 'aria-label': PW.T('Favourite'), onclick: function (e) { e.stopPropagation(); PW.post('favorite', {id: r.id}).then(function (x) { fav.style.opacity = x.favorite ? 1 : .55; K.toast(x.favorite ? PW.T('Saved to favourites') : PW.T('Removed from favourites')); }).catch(K.fail); }}, K.icon('heart', 16));
    if (!r.favorite) fav.style.opacity = .55;
    var warn = (r.conflict_allergens || []).concat(r.conflict_diets || []);
    return h('div', {class: 'rcard', role: 'button', tabindex: 0, onclick: o.onPick ? function () { o.onPick(r); } : open, onkeydown: function (e) { if (e.key === 'Enter') (o.onPick ? o.onPick(r) : open()); }},
      (function () {
        var src = PW.photo(r);
        return h('div', {class: 'pic' + (src ? ' photo' : ''), style: src ? null : PW.pic(r)},
          src ? h('img', {src: src, alt: '', loading: 'lazy', decoding: 'async'}) : r.title.charAt(0),
          o.noFav ? null : fav, h('span', {class: 'meal-t'}, PW.T(r.meal.charAt(0).toUpperCase() + r.meal.slice(1))));
      })(),
      h('div', {class: 'body'}, h('h3', null, r.title),
        h('div', {class: 'meta'}, h('span', null, r.total_min + ' ' + PW.T('min')), h('span', null, PW.n(r.nutrition.kcal) + ' ' + PW.T('kcal')), h('span', null, PW.$(r.cost) + ' / ' + PW.T('serving'))),
        h('div', null, PW.stars(r.rating), ' ', h('small', {class: 'muted'}, r.votes ? '(' + r.votes + ')' : '')),
        warn.length ? h('div', {class: 'tagrow'}, warn.map(function (w) { return h('span', {class: 'tag warn'}, PW.T('Contains') + ' ' + PW.T(w)); })) : h('div', {class: 'tagrow'}, (r.tags || []).slice(0, 3).map(function (t) { return h('span', {class: 'tag'}, PW.T(t)); }))));
  };

  /* ------------------------------------------------------------ gate */
  var HOME = {c: 'c/home', e: 'o/mine', a: 'o/dashboard'};
  /* ------------------------------------------------------- demo sign-in */
  PW.signin = function (root, onOk) {
    var T = (PW.T || function (x) { return x; }), user = 'demo', pass = '', msg = h('div', {class: 'res', hidden: true});
    function submit() {
      K.api('signin', {user: user, pass: pass}).then(function () { onOk(); }).catch(function (e) {
        msg.hidden = false; msg.textContent = (e && e.message) || 'Wrong username or password.';
      });
    }
    var userIn = h('input', {class: 'input', value: user, 'aria-label': 'Username', oninput: function (e) { user = e.target.value; }});
    var passIn = h('input', {class: 'input', type: 'password', 'aria-label': 'Password', oninput: function (e) { pass = e.target.value; }, onkeydown: function (e) { if (e.key === 'Enter') submit(); }});
    K.clear(root);
    root.appendChild(h('div', {class: 'gate'}, h('div', {class: 'gate-in', style: {maxWidth: '420px'}},
      h('div', {class: 'brand'}, 'PlateWise'),
      h('h1', {style: {fontSize: '28px'}}, T('Sign in')),
      h('div', {class: 'stack'}, K.field(T('Username'), userIn), K.field(T('Password'), passIn),
        h('button', {class: 'btn primary', type: 'button', onclick: submit}, T('Sign in')), msg),
      h('p', {style: {margin: '14px 0 0', fontSize: '13px', color: 'var(--muted)'}}, 'Demo account: demo \u00b7 demo1234'),
      h('div', {class: 'row', style: {marginTop: '14px'}}, h('a', {class: 'btn ghost', href: '#/gate'}, T('Back'))))));
    if (window.I18N) I18N.apply();
    passIn.focus();
  };

  PW.gate = function (root) {
    K.clear(root);
    function pick(mode) {
      if (["e", "a"].indexOf(mode) >= 0 && sessionStorage.getItem('pl_auth') !== '1') {
        return PW.signin(root, function () { sessionStorage.setItem('pl_auth', '1'); pick(mode); });
      }

      PW.get('who').then(function (w) {
        var u = mode === 'c' ? w.cooks[0] : (w.staff.filter(function (a) { return a.role === (mode === 'a' ? 'admin' : 'editor'); })[0] || w.staff[0]);
        localStorage.setItem('pw_u', u.id); localStorage.setItem('pw_mode', mode); PW.go(HOME[mode]);
      }).catch(K.fail);
    }
    var cols = ['#E0A100', '#4FA8A0', '#D10505', '#8E5BD6'];
    root.appendChild(h('div', {class: 'gate'}, h('div', {class: 'gate-in'},
      h('div', {class: 'brand'}, h('span', {class: 'logo'}, 'P'), 'PlateWise'),
      h('div', {class: 'strip'}, ['Breakfast', 'Lunch', 'Dinner', 'Snack'].map(function (l, i) { return h('span', {style: {borderColor: cols[i]}}, l); })),
      h('h1', null, 'Plan the week. ', h('em', null, 'Shop once, cook happy.')),
      h('p', {class: 'lead'}, 'A meal planner and grocery list: drop recipes on a week, see calories and cost, get one shopping list sorted by aisle, and cook from your pantry. Editors grow the recipe library and admins keep it tidy.'),
      h('div', {class: 'faces'},
        h('button', {class: 'face f1', type: 'button', onclick: function () { pick('c'); }}, K.icon('utensils', 30), h('h2', null, 'I cook at home'), h('p', null, 'Plan meals, auto-fill a week, shop by aisle, track nutrition and your pantry.'), h('span', {class: 'go'}, 'Open my kitchen', K.icon('chevr', 16))),
        h('button', {class: 'face f2', type: 'button', onclick: function () { pick('e'); }}, K.icon('book', 30), h('h2', null, 'I write recipes'), h('p', null, 'Draft recipes, send them to review, manage the ingredient catalog.'), h('span', {class: 'go'}, 'Open the editor desk', K.icon('chevr', 16))),
        h('button', {class: 'face f3', type: 'button', onclick: function () { pick('a'); }}, K.icon('chart', 30), h('h2', null, 'Kitchen admin'), h('p', null, 'Review queue, dashboard, reports, store prices, people and settings.'), h('span', {class: 'go'}, 'Open the dashboard', K.icon('chevr', 16)))),
      h('div', {class: 'tools'}, K.langPicker(), K.themeButton()),
      h('p', {class: 'demo-line', style: {margin: '14px 0 0', fontSize: '13px', color: 'var(--muted)'}}, 'Demo account: demo \u00b7 demo1234'))));
    if (window.I18N) I18N.apply();
  };

  /* ------------------------------------------------------------ rail shell */
  var CNAV = [['home', 'home', 'Home'], ['plan', 'calendar', 'Meal plan'], ['recipes', 'utensils', 'Recipes'], ['grocery', 'cart', 'Grocery list'], ['pantry', 'box', 'Pantry'], ['diary', 'flame', 'Nutrition'], ['collections', 'heart', 'Favourites'], ['household', 'users', 'Household'], ['alerts', 'bell', 'Alerts']];
  var ENAV = [['mine', 'book', 'My recipes'], ['write', 'plus', 'Write a recipe'], ['ingredients', 'list', 'Ingredients']];
  var ANAV = [['review', 'check', 'Review queue'], ['dashboard', 'chart', 'Dashboard'], ['reports', 'list', 'Reports'], ['stores', 'cart', 'Store prices'], ['people', 'users', 'People'], ['activity', 'clock', 'Activity'], ['settings', 'cog', 'Settings']];
  PW.shell = function (root, mode) {
    K.clear(root);
    var sb = h('aside', {class: 'osb no-print', id: 'osb'});
    function closeSb() { sb.classList.remove('open'); }
    sb.appendChild(h('div', {class: 'brandrow'}, h('span', {class: 'logo'}, 'P'), 'PlateWise'));
    sb.appendChild(h('button', {class: 'whoami', type: 'button', onclick: PW.switchUser}, K.avatar('?', 34), h('span', null, h('b', {id: 'sb-name'}, ''), h('small', {id: 'sb-role'}, ''))));
    var sbSearch = h('input', {type: 'search', class: 'sbsearch', placeholder: PW.T('Search recipes, food'), 'aria-label': 'Search', onkeydown: function (e) { if (e.key === 'Enter' && sbSearch.value.trim()) PW.go('c/recipes/' + encodeURIComponent(sbSearch.value.trim())); }});
    if (mode === 'c') sb.appendChild(h('div', {class: 'sbsearchbox'}, K.icon('search', 15), sbSearch));
    function group(title, items, pre, cls) {
      if (title) sb.appendChild(h('h6', {class: cls || '', hidden: cls ? true : null}, PW.T(title)));
      items.forEach(function (n) { sb.appendChild(h('a', {class: 'nav ' + (cls || ''), hidden: cls ? true : null, href: '#/' + pre + '/' + n[0], 'data-p': n[0], onclick: closeSb}, K.icon(n[1], 18), PW.T(n[2]), n[0] === 'alerts' ? h('span', {class: 'count', id: 'cnt-alerts', hidden: true}) : null)); });
    }
    if (mode === 'c') group('', CNAV, 'c');
    else { group('Recipes', ENAV, 'o'); group('Admin', ANAV, 'o', 'adm-only'); }
    sb.appendChild(h('div', {class: 'sp'}));
    sb.appendChild(h('div', {class: 'sbtools'}, K.langPicker(), K.themeButton(), h('a', {class: 'icon-btn', href: '#/gate', title: 'Switch side', 'aria-label': 'Switch side', onclick: function () { localStorage.removeItem('pw_mode'); }}, K.icon('swap', 18))));
    root.appendChild(h('div', {class: 'obar no-print'}, h('button', {class: 'icon-btn', 'aria-label': 'Menu', type: 'button', onclick: function () { sb.classList.toggle('open'); }}, K.icon('menu', 22)), h('b', null, 'PlateWise')));
    root.appendChild(h('div', {class: 'oapp'}, sb, h('main', {class: 'omain', id: 'content'})));
    PW.loadMe();
  };
  PW.isAdmin = function () { return !!(PW.me && PW.me.role === 'admin'); };
  PW.loadMe = function () {
    return PW.get('who').then(function (w) {
      var all = w.staff.concat(w.cooks), me = all.filter(function (u) { return u.id === PW.user(); })[0] || all[0];
      if (!me) return;
      PW.me = me; if (me.id !== PW.user()) localStorage.setItem('pw_u', me.id);
      var wn = document.getElementById('sb-name'); if (wn) { wn.textContent = me.name; document.getElementById('sb-role').textContent = PW.T({cook: 'Home cook', editor: 'Recipe editor', admin: 'Kitchen admin'}[me.role] || me.role); }
      var b = K.$('.whoami'); if (b && b.firstChild) b.replaceChild(K.avatar(me.name, 34), b.firstChild);
      K.$$('.adm-only').forEach(function (el) { el.hidden = !PW.isAdmin(); });
      PW.get('notifications').then(function (ns) { var c = ns.filter(function (x) { return !x.read; }).length; var el = document.getElementById('cnt-alerts'); if (el) { el.textContent = c; el.hidden = !c; } }).catch(function () {});
    }).catch(function () {});
  };
  PW.switchUser = function () {
    PW.get('who').then(function (w) {
      var staff = location.hash.indexOf('#/o') === 0, list = staff ? w.staff : w.cooks.slice(0, 24);
      var m = K.modal(PW.T('Who is signed in?'), h('div', {class: 'list', style: {maxHeight: '60vh', overflow: 'auto'}}, list.map(function (c) {
        return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { localStorage.setItem('pw_u', c.id); m.close(); K.toast(PW.T('Switched person')); PW.cache = null; PW.loadMe(); K.refresh(); }},
          K.avatar(c.name, 34), h('div', {class: 'grow'}, h('b', null, c.name), h('small', null, c.household || PW.T(c.role))), c.id === PW.user() ? K.badge(PW.T('Active'), 'ok') : null); })));
    }).catch(K.fail);
  };
  PW.mark = function (page) { K.$$('#osb a.nav').forEach(function (a) { a.classList.toggle('on', a.getAttribute('data-p') === page); }); };
  PW.lookups = function () { return PW.cache ? Promise.resolve(PW.cache) : PW.get('lookups').then(function (l) { PW.cache = l; return l; }); };
})();
