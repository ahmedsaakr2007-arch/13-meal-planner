/* PlateWise web app, part 4: admin pages (dashboard, reports, stores, people, activity, settings). */
(function () {
  'use strict';
  var h = K.h, PW = window.PW, O = PW.O, T = PW.T;
  function after() { if (window.I18N) I18N.apply(); }
  function rows(a, color) { return PW.barRows(a.map(function (x) { return {label: x.name, value: x.n !== undefined ? x.n : x.budget}; }), color); }

  O.dashboard = function (m) {
    PW.get('dashboard').then(function (d) {
      var k = d.kpi;
      m.appendChild(PW.title(T('Dashboard'), T('How the PlateWise community is eating and cooking.')));
      m.appendChild(h('div', {class: 'kpis'}, PW.kpi(T('Recipes'), PW.n(k.recipes), k.pending + ' ' + T('in review'), 'var(--accent)'), PW.kpi(T('Cooks'), PW.n(k.cooks), k.households + ' ' + T('households'), 'var(--teal)'),
        PW.kpi(T('Plans'), PW.n(k.plans), k.cooked_week + ' ' + T('meals cooked this week'), 'var(--orange)'), PW.kpi(T('Average rating'), String(k.avg_rating), PW.n(k.ratings) + ' ' + T('ratings'), 'var(--amber)'),
        PW.kpi(T('Pantry'), PW.n(k.pantry_expiring), T('items expiring within 3 days'), 'var(--muted)')));
      m.appendChild(h('div', {class: 'grid cols-2'}, K.card(T('Food logged, last 14 days'), K.line(d.trend.days.map(function (x, i) { return {label: x.slice(5), value: d.trend.logged[i]}; }))),
        K.card(T('Recipes by meal'), K.donut(d.by_meal.map(function (x, i) { return {label: T(x.name), value: x.n, color: ['#5EBD21', '#E16120', '#4FA8A0', '#B56800'][i % 4]}; })))));
      m.appendChild(h('div', {class: 'grid cols-3', style: {marginTop: '16px'}}, K.card(T('By cuisine'), rows(d.by_cuisine)), K.card(T('Most cooked'), h('div', {class: 'list'}, d.top.map(function (r) { return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { PW.go('c/recipe/' + r.id); }}, h('b', {class: 'grow'}, r.title), h('small', null, r.cooked + ' ' + T('times'))); }))),
        K.card(T('Best rated'), h('div', {class: 'list'}, d.best.map(function (r) { return h('div', {class: 'item'}, h('b', {class: 'grow'}, r.title), PW.stars(r.rating), h('small', null, r.votes)); })))));
      after();
    }).catch(K.fail);
  };

  O.reports = function (m) {
    PW.get('reports').then(function (d) {
      m.appendChild(PW.title(T('Reports'), T('Diets, allergies, budgets and shopping habits.'), K.btn(T('Export budgets'), 'ghost', function () { K.csv('budgets', ['Household', 'Budget'], d.budget.map(function (x) { return [x.name, x.budget]; })); }, 'download')));
      m.appendChild(h('div', {class: 'grid cols-2'}, K.card(T('Diets'), rows(d.diets)), K.card(T('Allergies'), rows(d.allergies, 'var(--red)')), K.card(T('Weekly budgets'), rows(d.budget, 'var(--amber)')), K.card(T('Busiest aisles'), rows(d.aisles, 'var(--teal)')),
        K.card(T('Most used ingredients'), rows(d.ingredients)), K.card(T('Spend by store'), rows(d.stores, 'var(--orange)')), K.card(T('Rating spread'), rows(d.rating_spread, 'var(--amber)')),
        K.card(T('Quick recipes'), h('div', {class: 'stack'}, h('b', {style: {fontSize: '28px'}}, d.quick), h('small', {class: 'muted'}, T('recipes ready in 30 minutes or less')), h('small', null, T('Never rated') + ':'), d.unrated.map(function (r) { return h('div', null, r.title); })))));
      after();
    }).catch(K.fail);
  };

  O.stores = function (m) {
    Promise.all([PW.lookups(), PW.get('ingredients')]).then(function (res) {
      var stores = res[0].stores, ings = res[1];
      var store = stores[0].id;
      var box = h('div');
      function draw() {
        var s = stores.filter(function (x) { return x.id === store; })[0];
        K.clear(box);
        box.appendChild(K.table({cols: [{key: 'name', label: T('Ingredient')}, {key: 'unit', label: T('Unit')}, {key: 'price', label: T('Base price')}, {key: 'x', label: s.name, render: function (r) { return PW.$(r.price * s.factor); }},
          {key: 'y', label: '', render: function (r) { return K.btn(T('Set price'), 'ghost', function () { set(s, r); }); }}], rows: ings, search: true, pageSize: 12}));
        after();
      }
      function set(s, r) {
        var p = K.input({type: 'number', step: 'any', min: 0, value: +(r.price * s.factor).toFixed(4)});
        var mm = K.modal(r.name + ' - ' + s.name, K.field(T('Price per') + ' ' + r.unit, p), [K.btn(T('Save'), 'primary', function () { PW.post('store/price', {store: s.id, ingredient: r.id, price: p.value}).then(function () { mm.close(); K.toast(T('Saved')); }).catch(K.fail); })]);
      }
      m.appendChild(PW.title(T('Stores'), T('Each store has a price level. Override single items to match its shelf.')));
      m.appendChild(h('div', {class: 'grid cols-4', style: {marginBottom: '16px'}}, stores.map(function (s) { return K.card(s.name, h('div', {class: 'stack'}, K.badge(T(s.kind)), h('b', {style: {fontSize: '24px', color: s.color}}, 'x' + s.factor), K.btn(T('Edit prices'), 'ghost', function () { store = s.id; draw(); }))); })));
      m.appendChild(K.card(T('Price list'), box)); draw();
    }).catch(K.fail);
  };

  O.people = function (m) {
    PW.get('people').then(function (rows) {
      m.appendChild(PW.title(T('People'), T('Cooks, editors and admins.')));
      m.appendChild(K.card(T('Accounts'), K.table({cols: [{key: 'name', label: T('Name'), render: function (r) { return h('span', {class: 'row'}, K.avatar(r.name, 26), r.name); }}, {key: 'email', label: T('Email')},
        {key: 'role', label: T('Role'), render: function (r) { return K.select([['cook', T('Cook')], ['editor', T('Editor')], ['admin', T('Admin')]], r.role, {onchange: function (e) { PW.post('user/set', {id: r.id, field: 'role', value: e.target.value}).then(function () { K.toast(T('Saved')); }).catch(function (x) { K.fail(x); K.refresh(); }); }}); }},
        {key: 'household', label: T('Household')}, {key: 'logged', label: T('Meals logged')}, {key: 'recipes', label: T('Recipes')},
        {key: 'active', label: T('Active'), render: function (r) { return h('input', {type: 'checkbox', checked: !!r.active, onchange: function (e) { PW.post('user/set', {id: r.id, field: 'active', value: e.target.checked ? 1 : 0}).then(function () { K.toast(T('Saved')); }).catch(K.fail); }}); }}], rows: rows, search: true, pageSize: 12})));
      after();
    }).catch(K.fail);
  };

  O.activity = function (m) {
    PW.get('activity').then(function (rows) {
      m.appendChild(PW.title(T('Activity'), T('Everything editors and admins changed.')));
      m.appendChild(K.card(T('Log'), K.table({cols: [{key: 'at', label: T('When'), render: function (r) { return PW.stamp(r.at); }}, {key: 'actor', label: T('Who')}, {key: 'action', label: T('Action'), render: function (r) { return K.badge(r.action); }}, {key: 'subject', label: T('Subject')}, {key: 'detail', label: T('Detail')}], rows: rows, search: true, pageSize: 15})));
      after();
    }).catch(K.fail);
  };

  O.settings = function (m) {
    PW.lookups().then(function (l) {
      var s = l.settings, f = {app_name: K.input({value: s.app_name}), default_budget: K.input({type: 'number', value: s.default_budget}), currency: K.input({value: s.currency, maxlength: 3})};
      m.appendChild(PW.title(T('Settings'), T('Defaults for new households.')));
      m.appendChild(K.card(T('General'), h('div', {class: 'stack', style: {maxWidth: '460px'}}, K.field(T('App name'), f.app_name), K.field(T('Default weekly budget'), f.default_budget), K.field(T('Currency'), f.currency), K.btn(T('Save'), 'primary', function () { PW.post('settings/save', {app_name: f.app_name.value, default_budget: f.default_budget.value, currency: f.currency.value}).then(function () { PW.cache = null; K.toast(T('Saved')); }).catch(K.fail); }))));
      after();
    });
  };
})();
