/*
 * انتخاب تم: روز (light) / شب (dark) / سیستم (system)
 *
 * - انتخاب کاربر در localStorage با کلید "loghmeh-theme" ذخیره می‌شود و بین
 *   صفحه‌ها و پس از Refresh حفظ می‌شود.
 * - حالت system از تنظیم مرورگر/سیستم‌عامل (prefers-color-scheme) پیروی می‌کند
 *   و با تغییر آن، بدون Reload عوض می‌شود.
 * - مقدار اولیه‌ی تم پیش از نمایش صفحه توسط اسکریپت کوچک داخل
 *   partials/theme_head.html ست می‌شود تا هنگام باز شدن صفحه پرش رنگ نداشته باشیم.
 */
(function () {
  "use strict";

  var KEY = "loghmeh-theme";
  var root = document.documentElement;
  var media = window.matchMedia("(prefers-color-scheme: dark)");

  var OPTIONS = [
    { value: "light",  label: "روز",   icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>' },
    { value: "dark",   label: "شب",    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>' },
    { value: "system", label: "سیستم", icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/></svg>' }
  ];

  function readPreference() {
    try {
      var value = localStorage.getItem(KEY);
      return value === "light" || value === "dark" ? value : "system";
    } catch (e) {
      return "system";
    }
  }

  function savePreference(value) {
    try { localStorage.setItem(KEY, value); } catch (e) { /* حالت خصوصی مرورگر */ }
  }

  function resolve(preference) {
    if (preference === "system") return media.matches ? "dark" : "light";
    return preference;
  }

  function apply(preference, animate) {
    if (animate) {
      root.classList.add("theme-animating");
      window.setTimeout(function () { root.classList.remove("theme-animating"); }, 350);
    }
    root.setAttribute("data-theme-pref", preference);
    root.setAttribute("data-theme", resolve(preference));
    refreshSwitch(preference);
  }

  /* ------------------------------ رابط کاربری ------------------------------ */
  var button, menu, options = [];

  function iconFor(preference) {
    for (var i = 0; i < OPTIONS.length; i++) {
      if (OPTIONS[i].value === preference) return OPTIONS[i].icon;
    }
    return OPTIONS[2].icon;
  }

  function refreshSwitch(preference) {
    if (!button) return;
    button.innerHTML = iconFor(preference);
    for (var i = 0; i < options.length; i++) {
      options[i].setAttribute("aria-checked", options[i].dataset.value === preference ? "true" : "false");
    }
  }

  function closeMenu() {
    menu.hidden = true;
    button.setAttribute("aria-expanded", "false");
  }

  function buildSwitch() {
    var wrapper = document.createElement("div");
    wrapper.className = "theme-switch";

    button = document.createElement("button");
    button.type = "button";
    button.className = "theme-switch__button";
    button.setAttribute("aria-label", "انتخاب تم سایت");
    button.setAttribute("aria-haspopup", "menu");
    button.setAttribute("aria-expanded", "false");

    menu = document.createElement("div");
    menu.className = "theme-switch__menu";
    menu.setAttribute("role", "menu");
    menu.hidden = true;

    OPTIONS.forEach(function (option) {
      var item = document.createElement("button");
      item.type = "button";
      item.className = "theme-switch__option";
      item.setAttribute("role", "menuitemradio");
      item.dataset.value = option.value;
      item.innerHTML = option.icon + "<span>" + option.label + "</span>";
      item.addEventListener("click", function () {
        savePreference(option.value);
        apply(option.value, true);
        closeMenu();
        button.focus();
      });
      options.push(item);
      menu.appendChild(item);
    });

    button.addEventListener("click", function () {
      var open = menu.hidden;
      menu.hidden = !open;
      button.setAttribute("aria-expanded", open ? "true" : "false");
    });

    document.addEventListener("click", function (event) {
      if (!wrapper.contains(event.target)) closeMenu();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !menu.hidden) { closeMenu(); button.focus(); }
    });

    wrapper.appendChild(menu);
    wrapper.appendChild(button);
    document.body.appendChild(wrapper);
    refreshSwitch(readPreference());
  }

  /* ------------------------------ شروع ------------------------------ */
  apply(readPreference(), false);

  // تغییر تنظیم سیستم‌عامل در حالت «سیستم»
  var onSystemChange = function () {
    if (readPreference() === "system") apply("system", true);
  };
  if (media.addEventListener) media.addEventListener("change", onSystemChange);
  else if (media.addListener) media.addListener(onSystemChange);

  // هماهنگی بین تب‌های باز
  window.addEventListener("storage", function (event) {
    if (event.key === KEY) apply(readPreference(), true);
  });

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", buildSwitch);
  else buildSwitch();
})();
