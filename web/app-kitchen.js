/* PlateWise web app, part 3: the kitchen team (editors): my recipes, the recipe editor, the ingredient catalogue, and the review queue. */
(function () {
  'use strict';
  var h = K.h, PW = window.PW, O = PW.O, T = PW.T;
  function after() { if (window.I18N) I18N.apply(); }
  function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }

  O.mine = function (m) {
    PW.get('mine').then(function (rows) {
      var by = {draft: 0, pending: 0, published: 0, hidden: 0};
      rows.forEach(function (r) { by[r.status] = (by[r.status] || 0) + 1; });
      m.appendChild(PW.title(T('My recipes'), T('Write, test and submit recipes. An admin reviews them before they go live.'), K.btn(T('Write a recipe'), 'primary', function () { PW.go('o/write'); }, 'plus')));
      m.appendChild(h('div', {class: 'kpis'}, PW.kpi(T('Published'), by.published, '', 'var(--accent)'), PW.kpi(T('In review'), by.pending, '', 'var(--amber)'), PW.kpi(T('Drafts'), by.draft, '', 'var(--teal)'), PW.kpi(T('Hidden'), by.hidden, '', 'var(--red)')));
      m.appendChild(K.card(T('All my recipes'), K.table({cols: [
        {key: 'title', label: T('Recipe')}, {key: 'meal', label: T('Meal'), render: function (r) { return T(cap(r.meal)); }}, {key: 'cuisine', label: T('Cuisine')},
        {key: 'status', label: T('Status'), render: function (r) { return PW.state(r.status); }},
        {key: 'nutrition', label: T('kcal'), render: function (r) { return PW.n(r.nutrition.kcal); }}, {key: 'cost', label: T('Cost'), render: function (r) { return PW.$(r.cost); }},
        {key: 'cooked', label: T('Cooked')}, {key: 'rating', label: T('Rating'), render: function (r) { return r.votes ? PW.stars(r.rating) : '-'; }},
        {key: 'x', label: '', render: function (r) { return K.btn(T('Edit'), 'ghost', function () { PW.go('o/write/' + r.id); }, 'edit'); }}], rows: rows, search: true, pageSize: 12})));
      after();
    }).catch(K.fail);
  };

  O.write = function (m) {
    var id = parseInt(PW.arg(2) || '0', 10);
    Promise.all([PW.lookups(), PW.get('ingredients'), id ? PW.get('recipe', {id: id}) : Promise.resolve(null)]).then(function (res) {
      var l = res[0], ings = res[1], r = res[2] || {title: '', cuisine: 'Home', meal: 'dinner', servings: 2, prep_min: 10, cook_min: 20, difficulty: 'Easy', description: '', ingredients: [{ingredient_id: ings[0].id, qty: 100}], steps: [{text: '', timer_min: 0}], tags: []};
      var f = {title: K.input({value: r.title}), cuisine: K.select(l.facets.cuisines, r.cuisine), meal: K.select(l.facets.slots.map(function (s) { return [s, T(cap(s))]; }), r.meal),
        servings: K.input({type: 'number', min: 1, max: 24, value: r.servings}), prep: K.input({type: 'number', min: 0, value: r.prep_min}), cook: K.input({type: 'number', min: 0, value: r.cook_min}),
        diff: K.select(['Easy', 'Medium', 'Hard'].map(function (x) { return [x, T(x)]; }), r.difficulty), desc: h('textarea', {rows: 3}, r.description || '')};
      var tags = (r.tags || []).slice(), ingRows = h('div', {class: 'stack'}), stepRows = h('div', {class: 'stack'}), live = h('div', {class: 'stack'}), lines = r.ingredients.map(function (x) { return {ingredient_id: x.ingredient_id, qty: x.qty, note: x.note || ''}; }), steps = r.steps.map(function (s) { return {text: s.text, timer_min: s.timer_min || 0}; });
      function drawIng() {
        K.clear(ingRows);
        lines.forEach(function (ln, i) {
          var sel = K.select(ings.map(function (x) { return [x.id, x.name + ' (' + x.unit + ')']; }), ln.ingredient_id, {onchange: function (e) { ln.ingredient_id = parseInt(e.target.value, 10); preview(); }});
          var q = K.input({type: 'number', min: 0, value: ln.qty, style: {width: '110px'}, oninput: function (e) { ln.qty = parseFloat(e.target.value) || 0; preview(); }});
          ingRows.appendChild(h('div', {class: 'row'}, sel, q, h('button', {class: 'icon-btn', type: 'button', 'aria-label': T('Remove'), onclick: function () { lines.splice(i, 1); drawIng(); preview(); }}, K.icon('trash', 14))));
        });
      }
      function drawSteps() {
        K.clear(stepRows);
        steps.forEach(function (s, i) {
          stepRows.appendChild(h('div', {class: 'row'}, h('span', {class: 'n step-n'}, i + 1), K.input({value: s.text, placeholder: T('Describe the step'), style: {flex: 1}, oninput: function (e) { s.text = e.target.value; }}),
            K.input({type: 'number', min: 0, value: s.timer_min, style: {width: '90px'}, title: T('Timer (min)'), oninput: function (e) { s.timer_min = parseInt(e.target.value, 10) || 0; }}),
            h('button', {class: 'icon-btn', type: 'button', 'aria-label': T('Remove'), onclick: function () { steps.splice(i, 1); drawSteps(); }}, K.icon('trash', 14))));
        });
      }
      function preview() {
        var map = {}; ings.forEach(function (x) { map[x.id] = x; });
        var t = {kcal: 0, protein: 0, carbs: 0, fat: 0, cost: 0}, sv = Math.max(1, parseInt(f.servings.value, 10) || 1), al = {};
        lines.forEach(function (ln) { var g = map[ln.ingredient_id]; if (!g) return; var u = g.unit === 'pc' ? 1 : 1; t.kcal += g.kcal * ln.qty * u; t.protein += g.protein * ln.qty * u; t.carbs += g.carbs * ln.qty * u; t.fat += g.fat * ln.qty * u; t.cost += g.price * ln.qty; if (g.allergen) al[g.allergen] = 1; });
        K.clear(live);
        live.appendChild(h('div', {class: 'row between'}, h('span', null, T('Calories per serving')), h('b', null, PW.n(t.kcal / sv))));
        live.appendChild(PW.macros({kcal: t.kcal / sv, protein: t.protein / sv, carbs: t.carbs / sv, fat: t.fat / sv}));
        live.appendChild(h('div', {class: 'row between'}, h('span', null, T('Cost per serving')), h('b', null, PW.$(t.cost / sv))));
        live.appendChild(h('div', {class: 'tagrow'}, Object.keys(al).map(function (a) { return h('span', {class: 'tag'}, T(a)); })));
      }
      f.servings.addEventListener('input', preview);
      drawIng(); drawSteps(); preview();
      var tagBox = PW.chips(l.facets.tags.map(function (t) { return [t, T(t)]; }), '', function (v) { var i = tags.indexOf(v); if (i > -1) tags.splice(i, 1); else tags.push(v); });
      function save(submit) {
        PW.post('recipe/save', {id: id, title: f.title.value, cuisine: f.cuisine.value, meal: f.meal.value, servings: f.servings.value, prep_min: f.prep.value, cook_min: f.cook.value, difficulty: f.diff.value, description: f.desc.value, tags: tags, ingredients: lines, steps: steps, submit: submit})
          .then(function () { K.toast(submit ? T('Sent for review') : T('Draft saved')); PW.go('o/mine'); }).catch(K.fail);
      }
      m.appendChild(PW.title(id ? T('Edit recipe') : T('Write a recipe'), T('Nutrition, cost and allergens are worked out from the ingredients as you type.'), h('div', {class: 'row'}, K.btn(T('Save draft'), 'ghost', function () { save(false); }), K.btn(T('Submit for review'), 'primary', function () { save(true); }, 'check'))));
      m.appendChild(h('div', {class: 'grid cols-main'}, h('div', {class: 'stack'},
        K.card(T('Basics'), h('div', {class: 'stack'}, K.field(T('Title'), f.title), K.field(T('Description'), f.desc), h('div', {class: 'row2'}, K.field(T('Cuisine'), f.cuisine), K.field(T('Meal'), f.meal)), h('div', {class: 'row2'}, K.field(T('Servings'), f.servings), K.field(T('Difficulty'), f.diff)), h('div', {class: 'row2'}, K.field(T('Prep (min)'), f.prep), K.field(T('Cook (min)'), f.cook)), h('div', null, h('small', {class: 'muted'}, T('Tags')), tagBox))),
        K.card(T('Ingredients'), h('div', {class: 'stack'}, ingRows, K.btn(T('Add ingredient'), 'ghost', function () { lines.push({ingredient_id: ings[0].id, qty: 100, note: ''}); drawIng(); preview(); }, 'plus'))),
        K.card(T('Method'), h('div', {class: 'stack'}, stepRows, K.btn(T('Add step'), 'ghost', function () { steps.push({text: '', timer_min: 0}); drawSteps(); }, 'plus')))),
        K.card(T('Live nutrition'), live)));
      after();
    }).catch(K.fail);
  };

  O.ingredients = function (m) {
    PW.get('ingredients').then(function (rows) {
      m.appendChild(PW.title(T('Ingredients'), T('The catalogue behind every recipe. Values are per gram, millilitre or piece.'), K.btn(T('Add ingredient'), 'primary', function () { edit(null); }, 'plus')));
      m.appendChild(K.card(T('Catalogue'), K.table({cols: [{key: 'name', label: T('Name')}, {key: 'aisle', label: T('Aisle'), render: function (r) { return T(r.aisle); }}, {key: 'unit', label: T('Unit')},
        {key: 'kcal', label: T('kcal'), render: function (r) { return PW.n(r.kcal, 2); }}, {key: 'protein', label: T('Protein'), render: function (r) { return PW.n(r.protein, 2); }},
        {key: 'price', label: T('Price'), render: function (r) { return PW.$(r.price); }}, {key: 'allergen', label: T('Allergen'), render: function (r) { return r.allergen ? K.badge(T(r.allergen), 'warn') : '-'; }},
        {key: 'x', label: '', render: function (r) { return K.btn(T('Edit'), 'ghost', function () { edit(r); }); }}], rows: rows, search: true, pageSize: 15})));
      after();
    }).catch(K.fail);
    function edit(r) {
      PW.lookups().then(function (l) {
        var f = {name: K.input({value: r ? r.name : ''}), aisle: K.select(l.facets.aisles, r ? r.aisle : 'Pantry'), unit: K.select(['g', 'ml', 'pc'], r ? r.unit : 'g')};
        ['kcal', 'protein', 'carbs', 'fat', 'fiber', 'price', 'shelf_days'].forEach(function (k) { f[k] = K.input({type: 'number', step: 'any', min: 0, value: r ? r[k] : 0}); });
        f.allergen = K.select([['', T('None')]].concat(l.facets.allergens), r ? r.allergen : '');
        var mm = K.modal(r ? T('Edit') + ' ' + r.name : T('Add ingredient'), h('div', {class: 'stack'}, K.field(T('Name'), f.name), h('div', {class: 'row2'}, K.field(T('Aisle'), f.aisle), K.field(T('Unit'), f.unit)), h('div', {class: 'row2'}, K.field(T('kcal'), f.kcal), K.field(T('Protein'), f.protein)), h('div', {class: 'row2'}, K.field(T('Carbs'), f.carbs), K.field(T('Fat'), f.fat)), h('div', {class: 'row2'}, K.field(T('Fiber'), f.fiber), K.field(T('Price'), f.price)), h('div', {class: 'row2'}, K.field(T('Allergen'), f.allergen), K.field(T('Shelf days'), f.shelf_days))),
          [K.btn(T('Save'), 'primary', function () { var b = {id: r ? r.id : 0}; Object.keys(f).forEach(function (k) { b[k] = f[k].value; }); PW.post('ingredient/save', b).then(function () { mm.close(); PW.cache = null; K.refresh(); }).catch(K.fail); })], {wide: true});
      });
    }
  };

  O.review = function (m) {
    PW.get('review').then(function (rows) {
      m.appendChild(PW.title(T('Review queue'), T('Recipes waiting for approval. Check nutrition, allergens and the method before publishing.')));
      if (!rows.length) { m.appendChild(PW.empty('check', T('Queue is empty'), T('Every submitted recipe has been reviewed.'))); return; }
      rows.forEach(function (r) {
        m.appendChild(K.card(r.title, h('div', {class: 'stack'}, h('div', {class: 'row'}, K.badge(T(cap(r.meal))), K.badge(r.cuisine), h('span', {class: 'muted'}, T('by') + ' ' + r.author), h('span', null, PW.n(r.nutrition.kcal) + ' ' + T('kcal')), h('span', null, PW.$(r.cost)), r.allergens.map(function (a) { return K.badge(T(a), 'warn'); })), h('p', null, r.description),
          h('div', {class: 'row'}, K.btn(T('Open'), 'ghost', function () { PW.go('c/recipe/' + r.id); }, 'book'), K.btn(T('Publish'), 'primary', function () { set(r, 'published'); }, 'check'), K.btn(T('Send back'), 'ghost', function () { set(r, 'draft'); }), K.btn(T('Hide'), 'danger', function () { set(r, 'hidden'); }, 'x')))));
      });
      after();
    }).catch(K.fail);
    function set(r, st) { PW.post('recipe/status', {id: r.id, status: st}).then(function () { K.toast(T('Updated')); K.refresh(); }).catch(K.fail); }
  };
})();
