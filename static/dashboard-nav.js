// Adds a sidebar to the dashboard and shows one feature section at a time.
// Does not modify app.js or the existing markup; it only toggles a CSS class.
(function () {
  var SECTIONS = {
    wall:      { label: '📹 Surveillance Wall',        sel: '.camera-card' },
    watchlist: { label: '👁️ Watchlist & Face Match',   sel: '.management-card' },
    floorplan: { label: '🗺️ Floorplan Trajectory',     sel: '#trajectory-section' },
    alerts:    { label: '🔔 Alerts Log',               sel: '.logs-card' }
  };
  var DEFAULT = 'wall';

  function build() {
    var nav = document.createElement('nav');
    nav.id = 'side-nav';
    var html = '<a class="sn-brand" href="/"><span style="font-size:24px">🚨</span><span><b>C.O.P.S. v4.0</b><small>Back to Home</small></span></a>';
    html += '<div class="sn-label">Dashboard</div>';
    Object.keys(SECTIONS).forEach(function (k) {
      html += '<a data-sec="' + k + '" href="#' + k + '">' + SECTIONS[k].label + '</a>';
    });
    html += '<a data-sec="all" href="#all">🧩 Show All</a>';
    html += '<div class="sn-label">Other pages</div>';
    html += '<a href="/crime-map">📍 Crime Danger Map</a><a href="/mobile">📱 Mobile Camera</a>';
    nav.innerHTML = html;
    document.body.appendChild(nav);
    document.body.classList.add('has-side-nav');
  }

  function show(key) {
    if (key !== 'all' && !SECTIONS[key]) key = DEFAULT;
    var grid = document.querySelector('.main-container');
    Object.keys(SECTIONS).forEach(function (k) {
      var el = document.querySelector(SECTIONS[k].sel);
      if (el) el.classList.toggle('sn-hidden', key !== 'all' && k !== key);
    });
    if (grid) {
      var inGrid = key === 'wall' || key === 'watchlist';
      grid.classList.toggle('sn-hidden', key === 'floorplan' || key === 'alerts');
      grid.classList.toggle('sn-single', inGrid);
    }
    document.querySelectorAll('#side-nav a[data-sec]').forEach(function (a) {
      a.classList.toggle('active', a.getAttribute('data-sec') === key);
    });
    window.scrollTo(0, 0);
    // Let canvases/maps that size themselves on layout pick up the change
    window.dispatchEvent(new Event('resize'));
  }

  function current() { return (location.hash || '').replace('#', '') || DEFAULT; }

  build();
  show(current());
  window.addEventListener('hashchange', function () { show(current()); });
})();
