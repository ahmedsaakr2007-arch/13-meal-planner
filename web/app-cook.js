/* PlateWise web app, part 2: the home cook's pages (home, plan, recipes, recipe and cook mode, grocery, pantry, nutrition, favourites, household, alerts). */
(function () {
  'use strict';
  var h = K.h, PW = window.PW, C = PW.C, T = PW.T;
  K.registerIcon('drop', 'M12 3s6 6.5 6 11a6 6 0 01-12 0c0-4.500 6-11 6-11z');
  var DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
  var SLOTS = [['breakfast', 'Breakfast'], ['lunch', 'Lunch'], ['dinner', 'Dinner'], ['snack', 'Snack']];
  function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }
  function slotLabel(s) { return T(cap(s)); }
  function iso(d) { return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2); }
  function shiftWeek(w, n) { var d = new Date(w + 'T00:00:00'); d.setDate(d.getDate() + 7 * n); return iso(d); }
  function after() { if (window.I18N) I18N.apply(); }

  /* ------------------------------------------------------------ add a meal to the plan */
  PW.pickMeal = function (planId, day, slot, onDone) {
    var list = h('div', {class: 'rgrid'}), q = K.input({type: 'search', placeholder: T('Search recipes')});
    var meal = slot;
    function draw() {
      PW.get('recipes', {q: q.value, meal: meal}).then(function (rows) {
        K.clear(list);
        if (!rows.length) list.appendChild(PW.empty('utensils', T('No recipes found'), T('Try another word or slot.')));
        rows.slice(0, 24).forEach(function (r) { list.appendChild(PW.recipeCard(r, {noFav: true, onPick: function () { add(r, false); }})); });
        after();
      }).catch(K.fail);
    }
    function add(r, override) {
      PW.post('plan/add', {plan: planId, day: day, slot: slot, recipe: r.id, override: override}).then(function () { m.close(); K.toast(T('Added to your plan')); if (onDone) onDone(); else K.refresh(); })
        .catch(function (e) { if (e.rule === 'M1' || e.rule === 'M2') K.confirm(T('Check this recipe'), e.message, T('Add anyway'), function () { add(r, true); }, true); else K.fail(e); });
    }
    q.addEventListener('input', function () { clearTimeout(q._t); q._t = setTimeout(draw, 250); });
    var m = K.modal(T(DAYS[day]) + ' - ' + slotLabel(slot), h('div', {class: 'stack'}, h('div', {class: 'row'}, q, PW.chips([['', T('Any meal')]].concat(SLOTS.map(function (s) { return [s[0], T(s[1])]; })), meal, function (v) { meal = v; draw(); })), list), null, {wide: true});
    draw();
  };

  /* ------------------------------------------------------------ home */
  C.home = function (m) {
    PW.get('home').then(function (d) {
      var name = (PW.me && PW.me.name || '').split(' ')[0];
      var sub = d.today.length ? T('Today you have') + ' ' + d.today.length + ' ' + T('meals planned.') : T('Nothing planned for today yet.');
      m.appendChild(h('div', {class: 'hero'}, h('small', null, T('Good to see you')), h('h2', null, T('Hello') + ', ' + name), h('p', null, sub),
        h('div', {class: 'row', style: {marginTop: '10px'}}, K.btn(T('Open my plan'), 'primary', function () { PW.go('c/plan'); }, 'calendar'), K.btn(T('Auto-fill the week'), 'ghost', function () { PW.post('plan/auto', {plan: d.plan_id}).then(function (r) { K.toast(r.added + ' ' + T('meals added')); K.refresh(); }).catch(K.fail); }, 'flame'))));
      var tg = d.diary.goals, tot = d.diary.total;
      m.appendChild(h('div', {class: 'kpis', style: {marginTop: '16px'}},
        PW.kpi(T('Week cost'), PW.$(d.plan.cost), T('Budget') + ' ' + PW.$(d.plan.budget), d.plan.budget_state === 'over' ? 'var(--red)' : 'var(--accent)', d.plan.budget_state === 'ok' ? '' : 'down'),
        PW.kpi(T('Meals cooked'), d.plan.cooked + ' / ' + d.plan.meal_count, T('this week'), 'var(--teal)'),
        PW.kpi(T('Shopping list'), d.grocery.done + ' / ' + d.grocery.count, d.grocery.count ? PW.$(d.grocery.total) : T('Not built yet'), 'var(--orange)'),
        PW.kpi(T('Logging streak'), d.streak + ' ' + T('days'), d.expiring ? d.expiring + ' ' + T('pantry items expire soon') : T('Pantry is fresh'), 'var(--amber)', d.expiring ? 'down' : 'up')));
      var todayBox = h('div', {class: 'stack'});
      if (!d.today.length) todayBox.appendChild(PW.empty('calendar', T('A free day'), T('Add a recipe or let the planner fill your week.')));
      d.today.forEach(function (x) {
        todayBox.appendChild(h('div', {class: 'item'}, h('span', {class: 'tag', style: {background: PW.TAGCOL[x.slot], color: '#101010'}}, slotLabel(x.slot)), h('div', {class: 'grow'}, h('b', null, x.title), h('small', null, x.total_min + ' ' + T('min') + ' - ' + PW.n(x.nutrition.kcal) + ' ' + T('kcal'))),
          x.cooked ? K.badge(T('Cooked'), 'ok') : K.btn(T('Cook'), 'primary', function () { PW.go('c/recipe/' + x.recipe_id + '/cook/' + x.id); }, 'flame')));
      });
      var energy = h('div', {class: 'stack'}, PW.ring(tot.kcal, tg.kcal), PW.macros(tot, tg), K.btn(T('Open nutrition'), 'ghost', function () { PW.go('c/diary'); }));
      m.appendChild(h('div', {class: 'grid cols-main'}, K.card(T('Today'), todayBox), K.card(T('Energy today'), energy)));
      var wk = h('div', {class: 'week', style: {marginTop: '16px'}}, d.days.map(function (dd) {
        return h('div', {class: 'dayc' + (dd.day === d.today_index ? ' today' : ''), style: {minHeight: 0}}, h('header', null, h('b', null, T(DAYS[dd.day])), h('small', null, PW.n(dd.kcal) + ' ' + T('kcal'))),
          dd.meals.slice(0, 3).map(function (x) { return h('div', {class: 'meal s-' + x.slot + (x.cooked ? ' done' : '')}, x.title); }), dd.meals.length ? null : h('small', {class: 'muted'}, T('Free')));
      }));
      m.appendChild(K.card(T('This week at a glance'), wk));
      if (d.ideas.length) m.appendChild(K.card(T('Use it before it expires'), h('div', {class: 'rgrid'}, d.ideas.map(function (r) { return PW.recipeCard(r); }))));
      m.appendChild(K.card(T('Picked for you'), h('div', {class: 'rgrid'}, d.picks.map(function (r) { return PW.recipeCard(r); })), K.btn(T('All recipes'), 'ghost', function () { PW.go('c/recipes'); })));
      after();
    }).catch(K.fail);
  };

  /* ------------------------------------------------------------ meal plan */
  /* the three steps the app is built around: plan, shop, cook */
  function flowStrip(active) {
    var steps = [['plan', T('Plan the week'), '#/c/plan'], ['shop', T('Shop from the list'), '#/c/grocery'], ['cook', T('Cook from the recipe'), '#/c/recipes']];
    return h('div', {class: 'flowstrip'}, steps.map(function (s, i) {
      return h('a', {class: 'fs' + (s[0] === active ? ' on' : ''), href: s[2]}, h('b', null, String(i + 1)), h('span', null, s[1]));
    }));
  }

  C.plan = function (m) {
    var week = PW.arg(2) || '';
    PW.get('plan', {week: week}).then(function (p) {
      var ws = p.plan.week_start, locked = p.plan.status === 'locked', pid = p.plan.id;
      var d1 = new Date(ws + 'T00:00:00'), d7 = new Date(ws + 'T00:00:00'); d7.setDate(d7.getDate() + 6);
      m.appendChild(PW.title(T('Meal plan'), PW.day(ws) + ' - ' + PW.day(iso(d7)), h('div', {class: 'row'},
        K.btn('', 'ghost', function () { PW.go('c/plan/' + shiftWeek(ws, -1)); }, 'chevl'), K.btn(T('This week'), 'ghost', function () { PW.go('c/plan'); }), K.btn('', 'ghost', function () { PW.go('c/plan/' + shiftWeek(ws, 1)); }, 'chevr'),
        PW.state(p.plan.status),
        locked ? K.btn(T('Unlock'), 'ghost', function () { PW.post('plan/lock', {plan: pid, lock: false}).then(function () { K.refresh(); }).catch(K.fail); }) : K.btn(T('Lock the week'), 'ghost', function () { PW.post('plan/lock', {plan: pid, lock: true}).then(function () { K.toast(T('Week locked')); K.refresh(); }).catch(K.fail); }, 'check'),
        locked ? null : K.btn(T('Auto-fill'), 'ghost', autoModal, 'flame'),
        K.btn(T('Build shopping list'), 'primary', function () { PW.post('grocery/build', {plan: pid}).then(function () { K.toast(T('Shopping list ready')); PW.go('c/grocery'); }).catch(K.fail); }, 'cart'))));
      m.appendChild(flowStrip('plan'));
      var pct = p.budget ? Math.min(100, 100 * p.cost / p.budget) : 0;
      m.appendChild(h('div', {class: 'grid cols-3', style: {marginBottom: '16px'}},
        K.card(T('Budget'), h('div', {class: 'stack'}, h('div', {class: 'row between'}, h('b', null, PW.$(p.cost)), h('span', {class: 'muted'}, T('of') + ' ' + PW.$(p.budget))), h('div', {class: 'budget ' + p.budget_state}, h('i', {style: {width: pct + '%'}})),
          p.budget_state === 'ok' ? h('small', {class: 'muted'}, T('You are within budget.')) : h('small', {class: p.budget_state === 'over' ? 'exp' : ''}, p.budget_state === 'over' ? T('Over budget. Swap a meal for a cheaper one.') : T('Close to the budget (90 percent).')))),
        K.card(T('Portions'), h('div', {class: 'stack'}, h('b', {style: {fontSize: '26px'}}, PW.n(p.portions, 1)), h('small', {class: 'muted'}, T('Every recipe is scaled to your household.')))),
        K.card(T('Progress'), h('div', {class: 'stack'}, h('b', {style: {fontSize: '26px'}}, p.cooked + ' / ' + p.meal_count), h('small', {class: 'muted'}, T('meals cooked this week'))))));
      if (p.expiring.length) m.appendChild(h('div', {class: 'alert warn'}, K.icon('alert', 16), T('Expiring soon:') + ' ' + p.expiring.slice(0, 4).map(function (e) { return e.name; }).join(', ')));
      var today = iso(new Date());
      var grid = h('div', {class: 'week'}, p.days.map(function (d) {
        var col = h('div', {class: 'dayc' + (d.date === today ? ' today' : '')}, h('header', null, h('b', null, T(DAYS[d.day])), h('small', null, PW.day(d.date).replace(/,? \d{4}$/, ''))));
        d.meals.forEach(function (x) {
          col.appendChild(h('button', {type: 'button', class: 'meal s-' + x.slot + (x.cooked ? ' done' : '') + (x.conflict.length ? ' warn' : ''), onclick: function () { mealMenu(x, locked); }},
            h('b', null, x.leftover_of ? T('Leftovers') + ': ' + x.title : x.title), h('small', null, slotLabel(x.slot) + ' - ' + x.total_min + ' ' + T('min') + (x.cooked ? ' - ' + T('cooked') : '')), x.conflict.length ? h('small', {class: 'exp'}, T('Contains') + ' ' + x.conflict.map(function (c) { return T(c); }).join(', ')) : null));
        });
        if (!locked) col.appendChild(h('button', {type: 'button', class: 'addslot', onclick: function () { slotPick(d.day, pid); }}, '+ ' + T('Add meal')));
        col.appendChild(h('div', {class: 'sp', style: {flex: 1}}));
        col.appendChild(h('small', {class: d.on_target === true ? 'badge ok' : 'muted', style: {textAlign: 'center'}}, d.meals.length ? PW.n(d.kcal) + ' ' + T('kcal') + ' - ' + PW.n(d.protein) + ' g ' + T('protein') + (d.on_target ? ' \u2713' : '') : T('Free day')));
        return col;
      }));
      m.appendChild(grid);
      after();
      function slotPick(day, planId) {
        var sel = 'dinner';
        var mm = K.modal(T('Which meal?'), PW.chips(SLOTS.map(function (s) { return [s[0], T(s[1])]; }), sel, function (v) { sel = v; }), [K.btn(T('Choose a recipe'), 'primary', function () { mm.close(); PW.pickMeal(planId, day, sel); })]);
      }
      function mealMenu(x, lk) {
        var servings = K.input({type: 'number', min: 0.5, max: 24, step: 0.5, value: x.servings});
        var acts = [K.btn(T('Open recipe'), 'ghost', function () { mm.close(); PW.go('c/recipe/' + x.recipe_id + '/s/' + x.servings); }, 'book')];
        if (!x.cooked) acts.push(K.btn(T('Cook now'), 'primary', function () { mm.close(); PW.go('c/recipe/' + x.recipe_id + '/cook/' + x.id); }, 'flame'));
        if (!lk && x.slot === 'dinner' && x.day < 6 && !x.leftover_of) acts.push(K.btn(T('Plan leftovers'), 'ghost', function () { PW.post('plan/leftover', {id: x.id}).then(function () { mm.close(); K.toast(T('Leftovers added to tomorrow lunch')); K.refresh(); }).catch(K.fail); }));
        if (!lk) acts.push(K.btn(T('Swap recipe'), 'ghost', function () { mm.close(); swapMenu(x); }, 'swap'));
        if (!lk) acts.push(K.btn(T('Remove'), 'danger', function () { PW.post('plan/remove', {id: x.id}).then(function () { mm.close(); K.refresh(); }).catch(K.fail); }, 'trash'));
        var body = h('div', {class: 'stack'}, h('div', {class: 'row'}, h('b', null, x.title), K.badge(slotLabel(x.slot))), h('div', {class: 'row'}, h('span', null, PW.n(x.nutrition.kcal) + ' ' + T('kcal') + ' / ' + T('serving')), h('span', null, PW.$(x.cost))),
          lk ? null : K.field(T('Servings to cook'), servings), h('div', {class: 'row'}, acts));
        var mm = K.modal(x.title, body, lk ? null : [K.btn(T('Save servings'), 'primary', function () { PW.post('plan/servings', {id: x.id, servings: servings.value}).then(function () { mm.close(); K.refresh(); }).catch(K.fail); })]);
      }
      function swapMenu(x) {
        PW.get('recipes', {meal: x.slot}).then(function (rs) {
          var sel = K.select(rs.filter(function (r) { return r.id !== x.recipe_id; }).map(function (r) { return [r.id, r.title]; }), '');
          function go(ov) { PW.post('plan/swap', {id: x.id, recipe: sel.value, override: ov}).then(function () { mm2.close(); K.toast(T('Swapped, servings kept')); K.refresh(); }).catch(K.fail); }
          var mm2 = K.modal(T('Swap this meal'), h('div', {class: 'stack'},
            h('p', {class: 'muted'}, T('Pick another') + ' ' + slotLabel(x.slot) + T(' recipe. The servings stay at ') + x.servings + '.'),
            K.field(T('Recipe'), sel)),
            [K.btn(T('Cancel'), 'ghost', function () { mm2.close(); }), K.btn(T('Swap'), 'primary', function () { go(false); })]);
        }).catch(K.fail);
      }
      function autoModal() {
        var picked = ['breakfast', 'lunch', 'dinner'], clear = false;
        var chips = h('div', {class: 'chips'}, SLOTS.map(function (s) { var b = h('button', {type: 'button', class: 'chip' + (picked.indexOf(s[0]) > -1 ? ' on' : ''), onclick: function () { var i = picked.indexOf(s[0]); if (i > -1) picked.splice(i, 1); else picked.push(s[0]); b.classList.toggle('on'); }}, T(s[1])); return b; }));
        var cb = h('input', {type: 'checkbox', onchange: function () { clear = cb.checked; }});
        var mm = K.modal(T('Auto-fill the week'), h('div', {class: 'stack'}, h('p', {class: 'muted'}, T('The planner picks recipes that fit your diet and allergies, avoids repeats, varies cuisines and keeps weekday cooking under 45 minutes.')), chips, h('label', {class: 'row'}, cb, T('Clear the week first'))),
          [K.btn(T('Fill my week'), 'primary', function () { PW.post('plan/auto', {plan: pid, slots: picked, clear: clear}).then(function (r) { mm.close(); K.toast(r.added + ' ' + T('meals added')); K.refresh(); }).catch(K.fail); })]);
      }
    }).catch(K.fail);
  };

  /* ------------------------------------------------------------ recipes */
  C.recipes = function (m) {
    var state = {q: decodeURIComponent(PW.arg(2) || ''), meal: '', cuisine: '', tag: '', diet: 'any', max_min: 0, sort: 'popular', fav: false};
    var list = h('div', {class: 'rgrid'}), count = h('small', {class: 'muted'}, '');
    var q = K.input({type: 'search', placeholder: T('Search by name or ingredient'), value: state.q});
    q.addEventListener('input', function () { clearTimeout(q._t); q._t = setTimeout(function () { state.q = q.value; draw(); }, 250); });
    function draw() {
      PW.get('recipes', {q: state.q, meal: state.meal, cuisine: state.cuisine, tag: state.tag, diet: state.diet === 'any' ? '' : state.diet, max_min: state.max_min, sort: state.sort, fav: state.fav}).then(function (rows) {
        K.clear(list); count.textContent = rows.length + ' ' + T('recipes');
        if (!rows.length) list.appendChild(PW.empty('utensils', T('No recipes found'), T('Loosen a filter.')));
        rows.slice(0, 60).forEach(function (r) { list.appendChild(PW.recipeCard(r)); });
        after();
      }).catch(K.fail);
    }
    PW.lookups().then(function (l) {
      var f = l.facets;
      m.appendChild(PW.title(T('Recipes'), T('Filter by meal, cuisine, diet and time. Every card shows calories and cost per serving.')));
      m.appendChild(h('div', {class: 'stack', style: {marginBottom: '16px'}},
        h('div', {class: 'row'}, q, K.select([['popular', T('Most popular')], ['rating', T('Top rated')], ['quick', T('Quickest')], ['cheap', T('Cheapest')], ['protein', T('Most protein')], ['new', T('Newest')]], 'popular', {onchange: function (e) { state.sort = e.target.value; draw(); }}), count),
        PW.chips([['', T('All meals')]].concat(SLOTS.map(function (s) { return [s[0], T(s[1])]; })), '', function (v) { state.meal = v; draw(); }),
        h('div', {class: 'row'}, K.select([['', T('Any cuisine')]].concat(f.cuisines.map(function (c) { return [c, c]; })), '', {onchange: function (e) { state.cuisine = e.target.value; draw(); }}),
          K.select(f.diets.map(function (x) { return [x, T(cap(x))]; }), 'any', {onchange: function (e) { state.diet = e.target.value; draw(); }}),
          K.select([[0, T('Any time')], [15, T('Up to 15 min')], [30, T('Up to 30 min')], [45, T('Up to 45 min')]], 0, {onchange: function (e) { state.max_min = parseInt(e.target.value, 10); draw(); }}),
          h('label', {class: 'row'}, h('input', {type: 'checkbox', onchange: function (e) { state.fav = e.target.checked; draw(); }}), T('Favourites only'))),
        PW.chips([['', T('All tags')]].concat(f.tags.map(function (t) { return [t, T(t)]; })), '', function (v) { state.tag = v; draw(); })));
      m.appendChild(list); draw();
    }).catch(K.fail);
  };

  /* ------------------------------------------------------------ one recipe and cook mode */
  C.recipe = function (m) {
    var id = parseInt(PW.arg(2), 10), sub = PW.arg(3), fourth = parseInt(PW.arg(4) || '0', 10);
    var mealId = sub === 'cook' ? fourth : 0, planned = sub === 's' ? fourth : 0;
    PW.get('recipe', {id: id}).then(function (r) {
      if (sub === 'cook') return cookMode(m, r, mealId);
      var serv = planned || r.servings, box = h('div');
      function draw(n) {
        PW.get('recipe', {id: id, servings: n}).then(function (x) { K.clear(box); box.appendChild(body(x, n)); after(); }).catch(K.fail);
      }
      function body(x, n) {
        var sv = K.input({type: 'number', min: 1, max: 24, value: n, style: {width: '90px'}});
        sv.addEventListener('change', function () { draw(parseInt(sv.value, 10) || x.servings); });
        var warn = (x.conflict_allergens || []).concat(x.conflict_diets || []);
        var ing = h('div', null, x.ingredients.map(function (i) { return h('div', {class: 'ingline'}, h('span', null, i.name), h('b', null, i.label)); }));
        var steps = h('div', null, x.steps.map(function (s) { return h('div', {class: 'step'}, h('span', {class: 'n'}, s.pos), h('div', null, s.text, s.timer_min ? h('small', {class: 'muted', style: {display: 'block'}}, '\u23F1 ' + s.timer_min + ' ' + T('min')) : null)); }));
        var addSel = {day: 0, slot: x.meal};
        return h('div', {class: 'stack'},
          h('div', {class: 'hero' + (PW.photo(x) ? ' photo' : ''), style: PW.photo(x) ? {backgroundImage: 'url(' + PW.photo(x) + ')'} : PW.pic(x)}, h('h2', null, x.title), h('p', null, x.description), h('div', {class: 'tagrow'}, x.tags.map(function (t) { return h('span', {class: 'tag'}, T(t)); }))),
          warn.length ? h('div', {class: 'alert bad'}, K.icon('alert', 16), T('Heads up: contains') + ' ' + warn.join(', ')) : null,
          h('div', {class: 'kpis'}, PW.kpi(T('Time'), x.total_min + ' ' + T('min'), T('Prep') + ' ' + x.prep_min + ' + ' + T('cook') + ' ' + x.cook_min, 'var(--orange)'), PW.kpi(T('Calories'), PW.n(x.nutrition.kcal), T('per serving'), 'var(--accent)'),
            PW.kpi(T('Cost'), PW.$(x.cost), T('per serving, cheapest store'), 'var(--amber)'), PW.kpi(T('Rating'), x.rating ? String(x.rating) : '-', x.votes + ' ' + T(x.votes === 1 ? 'review' : 'reviews'), 'var(--teal)')),
          h('div', {class: 'row'}, K.btn(T('Start cooking'), 'primary', function () { PW.go('c/recipe/' + id + '/cook'); }, 'flame'),
            K.btn(x.favorite ? T('Saved') : T('Save'), 'ghost', function () { PW.post('favorite', {id: id}).then(function (f) { K.toast(f.favorite ? T('Saved to favourites') : T('Removed from favourites')); K.refresh(); }).catch(K.fail); }, 'heart'),
            K.btn(T('Add to a collection'), 'ghost', function () { collectModal(id); }, 'plus'), K.btn(T('Add to my plan'), 'ghost', function () { planModal(x); }, 'calendar'), K.btn(T('Print'), 'ghost', function () { window.print(); }, 'printer')),
          h('div', {class: 'grid cols-main'}, K.card(T('Ingredients'), h('div', {class: 'stack'}, h('div', {class: 'row'}, h('span', null, T('Servings')), sv), ing)), K.card(T('Nutrition per serving'), h('div', {class: 'stack'}, h('div', {class: 'row between'}, h('span', null, T('Calories')), h('b', null, PW.n(x.nutrition.kcal))), PW.macros(x.nutrition), h('div', {class: 'row between'}, h('span', null, T('Fiber')), h('b', null, PW.n(x.nutrition.fiber, 1) + ' g')),
            h('div', {class: 'tagrow'}, x.diets.map(function (dd) { return h('span', {class: 'tag teal'}, T(cap(dd))); }))))),
          K.card(T('Method'), steps),
          K.card(T('Reviews'), x.reviews.length ? h('div', {class: 'list'}, x.reviews.map(function (v) { return h('div', {class: 'item'}, K.avatar(v.name, 30), h('div', {class: 'grow'}, h('b', null, v.name), h('div', null, PW.stars(v.stars)), h('small', null, v.comment)), h('small', {class: 'muted'}, PW.ago(v.created))); })) : h('p', {class: 'muted'}, T('No reviews yet. Cook it first, then rate it.')),
            K.btn(T('Rate this recipe'), 'ghost', function () { rateModal(id); }, 'star')),
          x.similar.length ? K.card(T('More') + ' ' + x.cuisine, h('div', {class: 'rgrid'}, x.similar.map(function (s) { return PW.recipeCard(s); }))) : null);
      }
      m.appendChild(PW.title(T('Recipe'), '', K.btn(T('Back to recipes'), 'ghost', function () { PW.go('c/recipes'); }, 'chevl')));
      m.appendChild(flowStrip('cook'));
      m.appendChild(box); draw(serv);
    }).catch(K.fail);
    function collectModal(rid) {
      PW.get('collections').then(function (cs) {
        var name = K.input({placeholder: T('New collection')});
        var mm = K.modal(T('Add to a collection'), h('div', {class: 'stack'}, cs.map(function (c) { return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { PW.post('collection/recipe', {id: c.id, recipe: rid, add: true}).then(function () { mm.close(); K.toast(T('Added'));}).catch(K.fail); }}, h('span', {class: 'dot', style: {background: c.color}}), h('b', {class: 'grow'}, c.name), h('small', null, c.recipes.length)); }), h('div', {class: 'row'}, name, K.btn(T('Create and add'), 'primary', function () { PW.post('collection/add', {name: name.value}).then(function (x) { return PW.post('collection/recipe', {id: x.id, recipe: rid, add: true}); }).then(function () { mm.close(); K.toast(T('Added')); }).catch(K.fail); }))));
      }).catch(K.fail);
    }
    function rateModal(rid) {
      var stars = 5, cm = K.input({placeholder: T('A short comment')});
      var mm = K.modal(T('Rate this recipe'), h('div', {class: 'stack'}, PW.chips([[5, '5 \u2605'], [4, '4 \u2605'], [3, '3 \u2605'], [2, '2 \u2605'], [1, '1 \u2605']], 5, function (v) { stars = parseInt(v, 10); }), K.field(T('Comment'), cm)), [K.btn(T('Send'), 'primary', function () { PW.post('rate', {id: rid, stars: stars, comment: cm.value}).then(function () { mm.close(); K.toast(T('Thanks for rating')); K.refresh(); }).catch(K.fail); })]);
    }
    function planModal(x) {
      PW.get('plan').then(function (p) {
        var day = K.select(DAYS.map(function (d, i) { return [i, T(d)]; }), 0), slot = K.select(SLOTS.map(function (s) { return [s[0], T(s[1])]; }), x.meal);
        function go(ov) { PW.post('plan/add', {plan: p.plan.id, day: day.value, slot: slot.value, recipe: x.id, override: ov}).then(function () { mm.close(); K.toast(T('Added to your plan')); }).catch(function (e) { if (e.rule === 'M1' || e.rule === 'M2') K.confirm(T('Check this recipe'), e.message, T('Add anyway'), function () { go(true); }, true); else K.fail(e); }); }
        var mm = K.modal(T('Add to my plan'), h('div', {class: 'row2'}, K.field(T('Day'), day), K.field(T('Meal'), slot)), [K.btn(T('Add'), 'primary', function () { go(false); })]);
      }).catch(K.fail);
    }
  };

  function cookMode(m, r, mealId) {
    var i = 0, steps = r.steps, timer = 0, left = 0;
    var box = h('div', {class: 'cook stack'});
    function draw() {
      K.clear(box);
      var s = steps[i];
      var tm = h('div', {class: 'big', id: 'cooktimer'}, left ? fmt(left) : '');
      box.appendChild(h('div', {class: 'row between'}, h('h3', null, r.title), h('b', null, T('Step') + ' ' + (i + 1) + ' / ' + steps.length)));
      box.appendChild(h('div', {class: 'stepn'}, s.text));
      if (s.timer_min) box.appendChild(h('div', {class: 'row'}, K.btn(T('Start timer') + ' ' + s.timer_min + ' ' + T('min'), 'ghost', function () { startTimer(s.timer_min * 60); }, 'clock'), tm));
      box.appendChild(h('div', {class: 'row'}, K.btn(T('Back'), 'ghost', function () { if (i > 0) { i--; draw(); } }, 'chevl'),
        i < steps.length - 1 ? K.btn(T('Next step'), 'primary', function () { i++; draw(); }, 'chevr') : K.btn(mealId ? T('Finish and log it') : T('Finish'), 'primary', finish, 'check'), K.btn(T('Exit'), 'ghost', function () { clearInterval(timer); PW.go('c/recipe/' + r.id); })));
      box.appendChild(h('details', null, h('summary', null, T('Ingredients')), r.ingredients.map(function (x) { return h('div', {class: 'ingline'}, h('span', null, x.name), h('b', null, x.label)); })));
      after();
    }
    function fmt(s) { return ('0' + Math.floor(s / 60)).slice(-2) + ':' + ('0' + (s % 60)).slice(-2); }
    function startTimer(sec) { clearInterval(timer); left = sec; timer = setInterval(function () { left--; var el = document.getElementById('cooktimer'); if (el) el.textContent = left > 0 ? fmt(left) : T('Done!'); if (left <= 0) clearInterval(timer); }, 1000); draw(); }
    function finish() {
      clearInterval(timer);
      if (!mealId) { PW.go('c/recipe/' + r.id); return; }
      PW.post('cook', {id: mealId}).then(function (x) { K.toast(T('Logged') + ' ' + PW.n(x.nutrition.kcal) + ' ' + T('kcal') + (x.used.length ? ' - ' + T('pantry updated') : '')); PW.go('c/diary'); }).catch(K.fail);
    }
    m.appendChild(box); draw();
  }

  /* ------------------------------------------------------------ grocery */
  C.grocery = function (m) {
    PW.get('grocery').then(function (g) {
      m.appendChild(PW.title(T('Shopping list'), g.list ? g.list.name : T('Build a list from your meal plan.'), g.list ? h('div', {class: 'row'},
        K.btn(T('Compare stores'), 'ghost', function () { compare(g); }, 'dollar'),
        K.btn(T('Add an item'), 'ghost', function () { addItem(g); }, 'plus'),
        K.btn(T('Finish shopping'), 'primary', function () { K.confirm(T('Finish shopping'), T('Checked items move into your pantry.'), T('Finish'), function () { PW.post('grocery/finish', {list: g.list.id}).then(function (r) { K.toast(r.moved + ' ' + T('items added to the pantry')); K.refresh(); }).catch(K.fail); }); }, 'check')) : null));
      m.appendChild(flowStrip('shop'));
      if (!g.list) {
        m.appendChild(K.card(T('No list yet'), h('div', {class: 'stack'}, PW.empty('cart', T('Nothing to buy yet'), T('Plan your meals first, then build the list. Pantry items are subtracted for you.')), K.btn(T('Open my plan'), 'primary', function () { PW.go('c/plan'); }))));
        return;
      }
      var pct = g.count ? Math.round(100 * g.done / g.count) : 0;
      m.appendChild(h('div', {class: 'kpis'}, PW.kpi(T('Items'), g.count, g.done + ' ' + T('in the basket'), 'var(--accent)'), PW.kpi(T('Estimated total'), PW.$(g.total), (g.stores.filter(function (x) { return x.id === g.store_id; })[0] || {}).name || '', 'var(--amber)'), PW.kpi(T('Progress'), pct + '%', '', 'var(--teal)')));
      m.appendChild(h('div', {class: 'row', style: {margin: '12px 0'}}, h('span', {class: 'muted'}, T('Store')), PW.chips(g.stores.map(function (x) { return [x.id, x.name]; }), g.store_id, function (v) { PW.post('grocery/store', {list: g.list.id, store: parseInt(v, 10)}).then(function () { K.refresh(); }).catch(K.fail); })));
      g.aisles.forEach(function (a) {
        m.appendChild(h('div', {class: 'aisle', style: {'--ac': a.color}}, h('header', null, h('b', null, T(a.aisle)), h('small', null, a.done + ' / ' + a.items.length)),
          a.items.map(function (it) {
            return h('div', {class: 'gitem' + (it.checked ? ' done' : '')}, h('input', {type: 'checkbox', checked: !!it.checked, onchange: function (e) { PW.post('grocery/check', {id: it.id, checked: e.target.checked}).then(function () { K.refresh(); }).catch(K.fail); }}),
              h('span', {class: 'grow'}, it.name, it.from_pantry ? h('small', {class: 'muted'}, ' (' + T('some in pantry') + ')') : null), h('b', null, it.label), h('small', {class: 'muted'}, PW.$(it.cost)),
              it.manual ? h('button', {class: 'icon-btn', 'aria-label': T('Remove'), onclick: function () { PW.post('grocery/remove', {id: it.id}).then(function () { K.refresh(); }).catch(K.fail); }}, K.icon('trash', 14)) : null);
          })));
      });
      after();
    }).catch(K.fail);
    function compare(g) {
      PW.get('grocery/compare', {id: g.list.id}).then(function (rows) {
        var mx = Math.max.apply(null, rows.map(function (r) { return r.total; }));
        K.modal(T('Compare stores'), h('div', {class: 'stack'}, rows.map(function (r) { return h('div', {class: 'bar-row'}, h('span', null, r.name, r.best ? ' \u2713' : ''), h('div', {class: 'bar'}, h('i', {style: {width: (100 * r.total / mx) + '%', background: r.color}})), h('b', null, PW.$(r.total))); }), h('small', {class: 'muted'}, T('The cheapest store saves you') + ' ' + PW.$(rows[0].saving_vs_dearest) + '.')));
        after();
      }).catch(K.fail);
    }
    function addItem(g) {
      PW.get('ingredients').then(function (ings) {
        var sel = K.select(ings.map(function (i) { return [i.id, i.name + ' (' + i.unit + ')']; }), ings[0].id), qty = K.input({type: 'number', min: 1, value: 100});
        var mm = K.modal(T('Add an item'), h('div', {class: 'row2'}, K.field(T('Ingredient'), sel), K.field(T('Quantity'), qty)), [K.btn(T('Add'), 'primary', function () { PW.post('grocery/add', {list: g.list.id, ingredient: parseInt(sel.value, 10), qty: parseFloat(qty.value)}).then(function () { mm.close(); K.refresh(); }).catch(K.fail); })]);
      }).catch(K.fail);
    }
  };

  /* ------------------------------------------------------------ pantry */
  C.pantry = function (m) {
    PW.get('pantry').then(function (p) {
      m.appendChild(PW.title(T('Pantry'), T('What you already have. Expiring items come first and feed the ideas below.'), K.btn(T('Add to pantry'), 'primary', function () { setItem(null); }, 'plus')));
      m.appendChild(h('div', {class: 'kpis'}, PW.kpi(T('Items'), p.items.length, '', 'var(--accent)'), PW.kpi(T('Expiring soon'), p.expiring, T('within 3 days'), 'var(--red)', p.expiring ? 'down' : ''), PW.kpi(T('Stock value'), PW.$(p.value), '', 'var(--amber)')));
      m.appendChild(K.card(T('Items'), K.table({cols: [
        {key: 'name', label: T('Item')}, {key: 'aisle', label: T('Aisle'), render: function (r) { return T(r.aisle); }},
        {key: 'label', label: T('Quantity')},
        {key: 'expires', label: T('Expires'), render: function (r) { return r.expires ? h('span', {class: r.expiring ? 'badge bad' : ''}, PW.day(r.expires) + (r.days_left < 0 ? ' - ' + T('expired') : '')) : '-'; }},
        {key: 'x', label: '', render: function (r) { return K.btn(T('Edit'), 'ghost', function () { setItem(r); }); }}], rows: p.items, search: true, pageSize: 12})));
      if (p.ideas.length) m.appendChild(K.card(T('Cook with what you have'), h('div', {class: 'rgrid'}, p.ideas.map(function (r) { return PW.recipeCard(r); }))));
      after();
    }).catch(K.fail);
    function setItem(it) {
      PW.get('ingredients').then(function (ings) {
        var sel = K.select(ings.map(function (i) { return [i.id, i.name + ' (' + i.unit + ')']; }), it ? it.ingredient_id : ings[0].id), qty = K.input({type: 'number', min: 0, value: it ? it.qty : 100}), ex = K.input({type: 'date', value: it ? it.expires : ''});
        var mm = K.modal(it ? T('Edit') + ' ' + it.name : T('Add to pantry'), h('div', {class: 'stack'}, K.field(T('Ingredient'), sel), h('div', {class: 'row2'}, K.field(T('Quantity'), qty), K.field(T('Expires'), ex))), [K.btn(T('Save'), 'primary', function () { PW.post('pantry/set', {ingredient: parseInt(sel.value, 10), qty: parseFloat(qty.value), expires: ex.value}).then(function () { mm.close(); K.refresh(); }).catch(K.fail); })]);
      }).catch(K.fail);
    }
  };

  /* ------------------------------------------------------------ nutrition diary */
  C.diary = function (m) {
    var day = PW.arg(2) || '';
    PW.get('diary', {day: day}).then(function (d) {
      m.appendChild(PW.title(T('Nutrition'), PW.day(d.day), h('div', {class: 'row'}, K.input({type: 'date', value: d.day, onchange: function (e) { PW.go('c/diary/' + e.target.value); }}), K.btn(T('Log food'), 'primary', function () { logModal(d); }, 'plus'), K.btn(T('My goals'), 'ghost', function () { goals(); }, 'cog'))));
      var wk = Math.max.apply(null, d.week.map(function (x) { return x.kcal; }).concat([d.goals.kcal]));
      m.appendChild(h('div', {class: 'grid cols-main'},
        K.card(T('Today'), h('div', {class: 'stack'}, PW.ring(d.total.kcal, d.goals.kcal, T('kcal')), PW.macros(d.total, d.goals), d.on_target ? K.badge(T('On target'), 'ok') : null)),
        K.card(T('Water'), h('div', {class: 'stack'}, h('div', {class: 'water'}, (function () { var a = []; for (var i = 1; i <= d.water_goal; i++) (function (i) { a.push(h('button', {type: 'button', class: 'glass' + (i <= d.water ? ' on' : ''), 'aria-label': i + ' ' + T('glasses'), onclick: function () { PW.post('water', {day: d.day, glasses: i === d.water ? i - 1 : i}).then(function () { K.refresh(); }).catch(K.fail); }}, K.icon('drop', 18))); })(i); return a; })()), h('small', {class: 'muted'}, d.water + ' / ' + d.water_goal + ' ' + T('glasses'))))));
      m.appendChild(K.card(T('Food log'), d.rows.length ? K.table({cols: [{key: 'slot', label: T('Meal'), render: function (r) { return slotLabel(r.slot); }}, {key: 'label', label: T('Food')}, {key: 'kcal', label: T('kcal'), render: function (r) { return PW.n(r.kcal); }}, {key: 'protein', label: T('Protein'), render: function (r) { return PW.n(r.protein) + ' g'; }}, {key: 'carbs', label: T('Carbs'), render: function (r) { return PW.n(r.carbs) + ' g'; }}, {key: 'fat', label: T('Fat'), render: function (r) { return PW.n(r.fat) + ' g'; }},
        {key: 'x', label: '', render: function (r) { return h('button', {class: 'icon-btn', 'aria-label': T('Remove'), onclick: function () { PW.post('diary/delete', {id: r.id}).then(function () { K.refresh(); }).catch(K.fail); }}, K.icon('trash', 14)); }}], rows: d.rows}) : PW.empty('utensils', T('Nothing logged'), T('Cook a planned meal or log food by hand.'))));
      m.appendChild(K.card(T('Last 7 days'), K.bars(d.week.map(function (x) { return {label: PW.day(x.day).replace(/,? \d{4}$/, ''), value: x.kcal, color: x.kcal > d.goals.kcal * 1.1 ? 'var(--red)' : 'var(--accent)'}; }), {height: 150})));
      after();
    }).catch(K.fail);
    function logModal(d) {
      var slot = K.select(SLOTS.map(function (s) { return [s[0], T(s[1])]; }), 'snack'), label = K.input({placeholder: T('What did you eat?')});
      var f = {kcal: K.input({type: 'number', min: 0, value: 200}), protein: K.input({type: 'number', min: 0, value: 10}), carbs: K.input({type: 'number', min: 0, value: 25}), fat: K.input({type: 'number', min: 0, value: 8})};
      var mm = K.modal(T('Log food'), h('div', {class: 'stack'}, h('div', {class: 'row2'}, K.field(T('Meal'), slot), K.field(T('Food'), label)), h('div', {class: 'row2'}, K.field(T('kcal'), f.kcal), K.field(T('Protein') + ' (g)', f.protein)), h('div', {class: 'row2'}, K.field(T('Carbs') + ' (g)', f.carbs), K.field(T('Fat') + ' (g)', f.fat))),
        [K.btn(T('Save'), 'primary', function () { PW.post('diary/add', {day: d.day, slot: slot.value, label: label.value, kcal: f.kcal.value, protein: f.protein.value, carbs: f.carbs.value, fat: f.fat.value}).then(function () { mm.close(); K.refresh(); }).catch(K.fail); })]);
    }
    function goals() {
      var u = PW.me, f = {kcal_goal: u.kcal_goal, protein_goal: u.protein_goal, carbs_goal: u.carbs_goal, fat_goal: u.fat_goal, water_goal: u.water_goal};
      var ins = {}, names = {kcal_goal: T('Calories'), protein_goal: T('Protein') + ' (g)', carbs_goal: T('Carbs') + ' (g)', fat_goal: T('Fat') + ' (g)', water_goal: T('Water') + ' (' + T('glasses') + ')'};
      Object.keys(f).forEach(function (k) { ins[k] = K.input({type: 'number', value: f[k]}); });
      PW.lookups().then(function (l) {
        var diet = K.select(l.facets.diets.map(function (x) { return [x, T(cap(x))]; }), u.diet || 'any'), al = K.input({value: u.allergies || '', placeholder: l.facets.allergens.join(', ')});
        var mm = K.modal(T('My goals'), h('div', {class: 'stack'}, Object.keys(f).map(function (k) { return K.field(names[k], ins[k]); }), K.field(T('Diet'), diet), K.field(T('Allergies'), al, T('Comma separated'))),
          [K.btn(T('Save'), 'primary', function () { var b = {diet: diet.value, allergies: al.value}; Object.keys(ins).forEach(function (k) { b[k] = ins[k].value; }); PW.post('goals', b).then(function (me) { PW.me = me; mm.close(); K.toast(T('Saved')); K.refresh(); }).catch(K.fail); })]);
      });
    }
  };

  /* ------------------------------------------------------------ collections */
  C.collections = function (m) {
    PW.get('collections').then(function (cs) {
      var name = K.input({placeholder: T('New collection')});
      m.appendChild(PW.title(T('Collections'), T('Your own recipe boxes.'), h('div', {class: 'row'}, name, K.btn(T('Create'), 'primary', function () { PW.post('collection/add', {name: name.value}).then(function () { K.refresh(); }).catch(K.fail); }, 'plus'))));
      if (!cs.length) m.appendChild(PW.empty('book', T('No collections'), T('Create one, then add recipes from their pages.')));
      cs.forEach(function (c) {
        m.appendChild(K.card(c.name, c.recipes.length ? h('div', {class: 'rgrid'}, c.recipes.map(function (r) { return h('div', null, PW.recipeCard(r), K.btn(T('Remove'), 'ghost', function () { PW.post('collection/recipe', {id: c.id, recipe: r.id, add: false}).then(function () { K.refresh(); }).catch(K.fail); })); })) : h('p', {class: 'muted'}, T('Empty for now.'))));
      });
      after();
    }).catch(K.fail);
  };

  /* ------------------------------------------------------------ household */
  C.household = function (m) {
    PW.get('household').then(function (d) {
      var bud = K.input({type: 'number', min: 10, value: d.household.weekly_budget});
      m.appendChild(PW.title(T('Household'), d.household.name, K.btn(T('Add a member'), 'primary', function () { member(null); }, 'plus')));
      m.appendChild(h('div', {class: 'grid cols-main'},
        K.card(T('People you cook for'), h('div', {class: 'list'}, d.members.map(function (x) { return h('div', {class: 'item'}, K.avatar(x.name, 34), h('div', {class: 'grow'}, h('b', null, x.name), h('small', null, T(cap(x.diet)) + (x.allergies ? ' - ' + x.allergies : '') + ' - ' + T('portion') + ' ' + x.portion)), K.btn(T('Edit'), 'ghost', function () { member(x); })); }).concat([h('small', {class: 'muted'}, T('Total portions') + ': ' + PW.n(d.portions, 1))]))),
        K.card(T('Weekly budget'), h('div', {class: 'stack'}, K.field(T('Budget per week'), bud, T('The plan turns amber at 90 percent and red above 100.')), K.btn(T('Save budget'), 'primary', function () { PW.post('budget', {budget: bud.value}).then(function () { K.toast(T('Saved')); K.refresh(); }).catch(K.fail); })))));
      after();
    }).catch(K.fail);
    function member(x) {
      PW.lookups().then(function (l) {
        var name = K.input({value: x ? x.name : ''}), diet = K.select(l.facets.diets.map(function (v) { return [v, T(cap(v))]; }), x ? x.diet : 'any'), al = K.input({value: x ? x.allergies : '', placeholder: l.facets.allergens.join(', ')}), por = K.input({type: 'number', min: 0.5, max: 2, step: 0.25, value: x ? x.portion : 1});
        var acts = [K.btn(T('Save'), 'primary', function () { PW.post('member/save', {id: x ? x.id : 0, name: name.value, diet: diet.value, allergies: al.value, portion: por.value}).then(function () { mm.close(); K.refresh(); }).catch(K.fail); })];
        if (x) acts.unshift(K.btn(T('Remove'), 'danger', function () { PW.post('member/remove', {id: x.id}).then(function () { mm.close(); K.refresh(); }).catch(K.fail); }));
        var mm = K.modal(x ? T('Edit') + ' ' + x.name : T('Add a member'), h('div', {class: 'stack'}, K.field(T('Name'), name), h('div', {class: 'row2'}, K.field(T('Diet'), diet), K.field(T('Portion'), por, '0.5 - 2')), K.field(T('Allergies'), al)), acts);
      });
    }
  };

  /* ------------------------------------------------------------ alerts */
  C.alerts = function (m) {
    PW.get('notifications').then(function (rows) {
      m.appendChild(PW.title(T('Alerts'), T('Expiring food, budget warnings and plan reminders.'), K.btn(T('Mark all read'), 'ghost', function () { PW.post('notifications/read', {}).then(function () { K.refresh(); }).catch(K.fail); }, 'check')));
      if (!rows.length) { m.appendChild(PW.empty('bell', T('All quiet'), T('Nothing needs your attention.'))); return; }
      m.appendChild(h('div', {class: 'list'}, rows.map(function (n) { return h('div', {class: 'item' + (n.read ? '' : ' unread'), style: {cursor: n.link ? 'pointer' : 'default'}, onclick: function () { if (n.link) PW.go(n.link.replace(/^#?\/?/, '')); }}, K.icon('bell', 18), h('div', {class: 'grow'}, h('b', null, n.title), h('small', null, n.body)), h('small', {class: 'muted'}, PW.ago(n.created))); })));
      after();
    }).catch(K.fail);
  };
})();
