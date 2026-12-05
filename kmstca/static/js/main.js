(() => {
  const root = document.documentElement;
  const body = document.body;

  // Follow the system colour scheme (or an explicit data-theme on <html>)
  const mq = matchMedia("(prefers-color-scheme: dark)");
  const theme = () => {
    const t = root.dataset.theme;
    body.classList.toggle("is-dark", t === "dark" || (!t && mq.matches));
  };
  theme();
  mq.addEventListener("change", theme);
  new MutationObserver(theme).observe(root, { attributes: true, attributeFilter: ["data-theme"] });

  // Mobile navigation
  const nav = document.getElementById("navigation");
  const toggle = nav && nav.querySelector(".js-menu-toggle");
  if (toggle) {
    const openLabel = toggle.dataset.open;
    const closeLabel = toggle.dataset.close;
    toggle.addEventListener("click", () => {
      const open = nav.classList.toggle("has-menu-open");
      toggle.setAttribute("aria-expanded", open);
      toggle.textContent = open ? closeLabel : openLabel;
    });
  }

  // Accordions
  document.querySelectorAll(".p-accordion__tab").forEach((tab) =>
    tab.addEventListener("click", () => {
      const open = tab.getAttribute("aria-expanded") === "true";
      tab.setAttribute("aria-expanded", !open);
      document.getElementById(tab.getAttribute("aria-controls")).setAttribute("aria-hidden", open);
    }),
  );

  // News category tabs
  document.querySelectorAll("[data-news-tabs]").forEach((list) => {
    const tabs = [...list.querySelectorAll(".p-tabs__link")];
    const items = document.querySelectorAll(`#${list.dataset.newsTabs} .p-list__item`);
    tabs.forEach((tab) =>
      tab.addEventListener("click", () => {
        tabs.forEach((t) => t.setAttribute("aria-selected", t === tab));
        const f = tab.dataset.f;
        items.forEach((li) => {
          li.hidden = f !== "all" && li.dataset.c !== f;
        });
      }),
    );
  });
})();
