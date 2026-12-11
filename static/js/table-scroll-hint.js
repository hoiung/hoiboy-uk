/* Swipe indicator for the wide tables (.sub-processor-table wrappers: the
   legal sub-processor tables and the pricing matrix). The operator's pattern
   for wide tables on a phone (the mobile-table-scroll skill, first built for
   dancesimple-org#6): on mobile the table scrolls sideways, the native
   scrollbar is hidden (phones flash it before any touch, which reads as a
   stuck bar), a hint line says to swipe, and this script draws a thin thumb
   under the table only while it is being swiped.
   Each wrapper is tagged `fits` while its table does NOT overflow, and the
   CSS hides the hint for `fits` wrappers, so the hint shows only when there
   is something to swipe to. Without JS the hint still shows on mobile and
   the table still scrolls. The thumb is decorative (aria-hidden) and is
   styled through CSSOM properties only: the CSP blocks setAttribute("style"). */
(function () {
  "use strict";

  function enhance(wrap) {
    var thumb = null;
    var fadeTimer = null;

    function paint() {
      var track = wrap.clientWidth;
      var width = Math.max(40, track * (track / wrap.scrollWidth));
      var range = wrap.scrollWidth - track;
      var progress = range > 0 ? wrap.scrollLeft / range : 0;
      thumb.style.width = width + "px";
      thumb.style.transform =
        "translateX(" + progress * (track - width) + "px)";
    }

    function classify() {
      /* A hidden wrapper measures 0 wide: never classify what cannot be
         measured. The ResizeObserver fires again once it has a box. */
      if (!wrap.clientWidth) { return; }
      var overflows = wrap.scrollWidth > wrap.clientWidth;
      wrap.classList.toggle("fits", !overflows);
      if (!overflows) { return; }
      if (!thumb) {
        thumb = document.createElement("div");
        thumb.className = "table-scroll-thumb";
        thumb.setAttribute("aria-hidden", "true");
        wrap.appendChild(thumb);
        wrap.addEventListener("scroll", function () {
          paint();
          wrap.classList.add("is-scrolling");
          if (fadeTimer) { clearTimeout(fadeTimer); }
          fadeTimer = setTimeout(function () {
            wrap.classList.remove("is-scrolling");
          }, 700);
        }, { passive: true });
      }
      paint();
    }

    /* ResizeObserver on the wrapper, not window.resize: it also fires when a
       hidden wrapper gets a box again, and on rotation. window.resize is the
       fallback for engines without ResizeObserver. */
    if (typeof ResizeObserver !== "undefined") {
      new ResizeObserver(classify).observe(wrap);
    } else {
      window.addEventListener("resize", classify, { passive: true });
    }
    classify();
  }

  document.querySelectorAll(".sub-processor-table").forEach(enhance);
}());
