// A static stand-in of the tariff admin for the reference UI autotests: state in the browser storage, a fresh
// browser context — the initial data. Delays imitate a real backend so the tests must wait, not race.
const Stand = (() => {
  const USERS = { "admin@example.com": "admin" };
  const SEED = [
    { id: 1, name: "Центр — дневной", price: 300 },
    { id: 2, name: "Центр — ночной", price: 100 },
    { id: 3, name: "Аэропорт — сутки", price: 1500 },
  ];
  const later = (fn, ms) => setTimeout(fn, ms);
  const load = () => JSON.parse(localStorage.getItem("tariffs") || JSON.stringify(SEED));
  const save = (rows) => localStorage.setItem("tariffs", JSON.stringify(rows));

  function login() {
    const form = document.getElementById("login-form");
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const email = form.email.value.trim();
      const ok = USERS[email] && USERS[email] === form.password.value;
      later(() => {
        if (!ok) {
          document.getElementById("login-error").hidden = false;
          return;
        }
        sessionStorage.setItem("user", email);
        location.href = "/tariffs.html";
      }, 300);
    });
  }

  function tariffs() {
    const user = sessionStorage.getItem("user");
    if (!user) {
      location.href = "/login.html";
      return;
    }
    document.querySelector('[data-testid="user-email"]').textContent = user;
    document.getElementById("logout").onclick = () => {
      sessionStorage.removeItem("user");
      location.href = "/login.html";
    };
    const list = document.getElementById("tariffs");
    const search = document.getElementById("search");
    const form = document.getElementById("tariff-form");
    const confirm = document.getElementById("confirm");
    let pending = null;

    const render = () => {
      const q = search.value.trim().toLowerCase();
      list.replaceChildren(...load().filter((t) => t.name.toLowerCase().includes(q)).map((t) => {
        const li = document.createElement("li");
        li.dataset.testid = "tariff-row";
        const name = document.createElement("span");
        name.textContent = `${t.name} — ${t.price} ₸/ч`;
        const del = document.createElement("button");
        del.type = "button";
        del.textContent = "Удалить";
        del.setAttribute("aria-label", `Удалить ${t.name}`);
        del.onclick = () => { pending = t.id; confirm.hidden = false; };
        li.append(name, del);
        return li;
      }));
      list.setAttribute("aria-busy", "false");
    };

    search.addEventListener("input", () => later(render, 200));
    document.getElementById("add-tariff").onclick = () => { form.hidden = false; };
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const rows = load();
      rows.push({ id: Date.now(), name: form.name.value.trim(), price: Number(form.price.value) });
      later(() => { save(rows); form.reset(); form.hidden = true; render(); }, 300);
    });
    document.getElementById("confirm-no").onclick = () => { confirm.hidden = true; };
    document.getElementById("confirm-yes").onclick = () => {
      const rows = load().filter((t) => t.id !== pending);
      later(() => { save(rows); confirm.hidden = true; render(); }, 300);
    };
    document.getElementById("cookies-ok").onclick = () => {
      localStorage.setItem("cookies", "ok");
      document.getElementById("cookies").hidden = true;
    };
    later(render, 400);
    if (!localStorage.getItem("cookies")) later(() => { document.getElementById("cookies").hidden = false; }, 500);
  }

  return { login, tariffs };
})();
