/* دواپيديا: بيظهر تنبيه إن السعر ممكن يكون اتغيّر لو تاريخ آخر تحديث للسعر أقدم من ٦ شهور.
   التاريخ في data-pu على سطر "آخر تحديث للسعر" في كل صفحة دواء. */
(function () {
  var LIMIT = 180 * 24 * 60 * 60 * 1000; /* ٦ شهور تقريبًا */
  var els = document.querySelectorAll('[data-pu]');
  for (var i = 0; i < els.length; i++) {
    var el = els[i], d = el.getAttribute('data-pu');
    if (!d) continue;
    var t = Date.parse(d + 'T00:00:00Z');
    if (isNaN(t)) continue;
    if (Date.now() - t > LIMIT) {
      var s = document.createElement('span');
      s.textContent = '· السعر ممكن يكون اتغيّر — راجع العبوة أو الصيدلية';
      s.style.display = 'block';
      s.style.color = '#b45309';
      s.style.marginTop = '2px';
      el.appendChild(s);
    }
  }
})();
