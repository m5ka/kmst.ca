(() => {
  // Guilloche: the braided rope printed along the edges of passports and
  // banknotes. One rope of phase-shifted waves spans the band; a slower
  // counter-rope with a swelling envelope crosses it. Purely decorative.
  const svg = document.querySelector(".sso__guilloche");
  if (svg) {
    const W = 400, H = 168, CY = H * 0.46, STEPS = 160;
    const ns = "http://www.w3.org/2000/svg";
    const ropes = [
      { lines: 18, periods: 5, amp: (t) => H * 0.36 },
      { lines: 12, periods: 2, amp: (t) => H * (0.18 + 0.16 * Math.sin(t * 2) ** 2) },
    ];
    let i = 0;
    for (const rope of ropes) {
      for (let n = 0; n < rope.lines; n++) {
        const phase = (n / rope.lines) * Math.PI * 2;
        let d = "";
        for (let s = 0; s <= STEPS; s++) {
          const x = (s / STEPS) * W;
          const t = (x / W) * Math.PI * 2;
          const y = CY + rope.amp(t) * Math.sin(t * rope.periods + phase);
          d += `${s ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`;
        }
        const path = document.createElementNS(ns, "path");
        path.setAttribute("d", d);
        svg.appendChild(path);
        path.style.setProperty("--len", Math.ceil(path.getTotalLength()));
        path.style.setProperty("--i", i++);
      }
    }
  }

  // Group the citizen ID as it is structured: YYMMDD SSSS C. The server
  // strips the spaces again.
  const id = document.querySelector(".sso__field--id input");
  if (id) {
    const group = (digits) =>
      [digits.slice(0, 6), digits.slice(6, 10), digits.slice(10, 11)].filter(Boolean).join(" ");
    const format = () => {
      const atEnd = id.selectionStart === id.value.length;
      const digits = id.value.replace(/\D/g, "").slice(0, 11);
      const next = group(digits);
      if (next !== id.value && atEnd) id.value = next;
    };
    id.addEventListener("input", format);
    format();
  }
})();
