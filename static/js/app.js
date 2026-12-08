/* Faollik platformasi — interaktiv qismlar (kutubxonasiz) */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

  /* ---- Mobil menyu ---- */
  const sidebar = $(".sidebar"), backdrop = $(".backdrop");
  $$(".menu-btn").forEach((b) => b.addEventListener("click", () => {
    sidebar && sidebar.classList.toggle("open");
    backdrop && backdrop.classList.toggle("show");
  }));
  backdrop && backdrop.addEventListener("click", () => { sidebar.classList.remove("open"); backdrop.classList.remove("show"); });

  /* ---- Toastlar ---- */
  $$(".toast").forEach((t) => {
    const close = () => { t.style.opacity = "0"; setTimeout(() => t.remove(), 250); };
    t.querySelector("button")?.addEventListener("click", close);
    setTimeout(close, 7000);
  });

  /* ---- O'chirishni tasdiqlash ---- */
  $$("[data-confirm]").forEach((el) => el.addEventListener("submit", (e) => {
    if (!confirm(el.dataset.confirm)) e.preventDefault();
  }));

  /* ---- Fakultet -> tyutorlar ---- */
  const tutorsData = $("#tutors-data");
  if (tutorsData) {
    const map = JSON.parse(tutorsData.textContent || "{}");
    const fac = $("#id_faculty"), tut = $("#id_tutor");
    if (fac && tut) {
      const selected = tut.value;
      const fill = (keep) => {
        const list = map[fac.value] || [];
        tut.innerHTML = "";
        const ph = document.createElement("option");
        ph.value = "";
        ph.textContent = !fac.value ? "— Avval fakultetni tanlang —" : (list.length ? "— Tyutorni tanlang —" : "Bu fakultetga tyutor biriktirilmagan");
        tut.appendChild(ph);
        list.forEach((t) => {
          const o = document.createElement("option");
          o.value = t.id; o.textContent = t.name;
          if (keep && String(t.id) === String(keep)) o.selected = true;
          tut.appendChild(o);
        });
        tut.disabled = !fac.value || !list.length;
      };
      fill(selected);
      fac.addEventListener("change", () => fill(null));
    }
  }

  /* ---- Telefon formati ---- */
  const phone = $("#id_phone");
  if (phone) {
    phone.addEventListener("focus", () => { if (!phone.value) phone.value = "+998 "; });
    phone.addEventListener("input", () => {
      let d = phone.value.replace(/\D/g, "");
      if (d.length < 3) d = "998";
      else if (!d.startsWith("998")) d = "998" + d;
      d = d.slice(0, 12);
      const p = [d.slice(0, 3), d.slice(3, 5), d.slice(5, 8), d.slice(8, 10), d.slice(10, 12)].filter(Boolean);
      phone.value = "+" + p.join(" ");
    });
  }

  /* ---- So'z hisoblagich ---- */
  $$("textarea[data-word-limit]").forEach((ta) => {
    const limit = +ta.dataset.wordLimit;
    const box = document.createElement("div");
    box.className = "counter";
    box.innerHTML = '<span class="txt"></span><div class="bar"><span></span></div>';
    ta.after(box);
    const upd = () => {
      const n = (ta.value.trim().match(/\S+/g) || []).length;
      box.querySelector(".txt").textContent = `${n} / ${limit} so‘z` + (n > limit ? ` — ${n - limit} ta ortiqcha!` : "");
      box.querySelector(".bar span").style.width = Math.min(100, (n / limit) * 100) + "%";
      box.classList.toggle("over", n > limit);
    };
    ta.addEventListener("input", upd);
    upd();
  });

  /* ---- Textarea avtomatik balandlik ---- */
  $$("textarea.input").forEach((ta) => {
    const fit = () => { ta.style.height = "auto"; ta.style.height = Math.max(ta.scrollHeight + 2, 48) + "px"; };
    ta.addEventListener("input", fit);
    setTimeout(fit, 0);
  });

  /* ---- Rasm yuklash (drag & drop, ko'rish, limit) ---- */
  const dz = $(".dropzone");
  if (dz) {
    const input = $("#images-input");
    const max = +dz.dataset.max;
    const box = $("#new-previews");
    const info = $("#images-info");
    let files = [];

    const existingCount = () => $$(".preview.existing").filter((p) => !p.classList.contains("removed")).length;

    const sync = () => {
      const dt = new DataTransfer();
      files.forEach((f) => dt.items.add(f));
      input.files = dt.files;
      box.innerHTML = "";
      files.forEach((f, i) => {
        const div = document.createElement("div");
        div.className = "preview";
        const img = document.createElement("img");
        img.src = URL.createObjectURL(f);
        const b = document.createElement("button");
        b.type = "button"; b.textContent = "✕"; b.title = "Olib tashlash";
        b.onclick = () => { files.splice(i, 1); sync(); };
        div.append(img, b);
        box.appendChild(div);
      });
      const total = existingCount() + files.length;
      info.textContent = `${total} / ${max} ta rasm`;
      info.className = "badge " + (total > max ? "danger" : total ? "success" : "gray");
      dz.classList.toggle("hidden", total >= max);
    };

    const add = (list) => {
      const room = max - existingCount() - files.length;
      const imgs = Array.from(list).filter((f) => f.type.startsWith("image/"));
      if (imgs.length > room) alert(`Ko‘pi bilan ${max} ta rasm qo‘shish mumkin. Ortiqchalari olinmadi.`);
      files = files.concat(imgs.slice(0, Math.max(0, room)));
      sync();
    };

    dz.addEventListener("click", () => { const p = document.createElement("input"); p.type = "file"; p.accept = "image/*"; p.multiple = true; p.onchange = () => add(p.files); p.click(); });
    ["dragenter", "dragover"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("drag"); }));
    ["dragleave", "drop"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove("drag"); }));
    dz.addEventListener("drop", (e) => add(e.dataTransfer.files));
    input.addEventListener("change", () => { if (input.files.length !== files.length) { const l = Array.from(input.files); files = []; add(l); } });

    $$(".preview.existing input[type=checkbox]").forEach((cb) => cb.addEventListener("change", () => {
      cb.closest(".preview").classList.toggle("removed", cb.checked);
      sync();
    }));
    sync();
  }

  /* ---- Avatar oldindan ko'rish ---- */
  const av = $("#id_avatar");
  if (av) av.addEventListener("change", () => {
    const f = av.files[0];
    if (!f) return;
    const holder = $("#avatar-preview");
    const img = document.createElement("img");
    img.className = "avatar xl";
    img.src = URL.createObjectURL(f);
    holder.replaceWith(img);
    img.id = "avatar-preview";
  });

  /* ---- Telegram tasdiqlashni kutish ---- */
  const gate = $("[data-status-url]");
  if (gate) {
    const url = gate.dataset.statusUrl;
    const next = gate.dataset.next;
    let tries = 0;
    const tick = async () => {
      tries++;
      try {
        const r = await fetch(url + (tries % 5 === 0 ? "?force=1" : ""), { headers: { "X-Requested-With": "fetch" } });
        const d = await r.json();
        if (d.allowed) { window.location.href = next; return; }
        if (d.linked && gate.dataset.linked !== "1") { window.location.reload(); return; }
      } catch (e) { /* tarmoq xatosi — keyingi urinish */ }
      if (tries < 200) setTimeout(tick, 3000);
    };
    setTimeout(tick, 3000);
  }

  /* ---- Yuklab olishda "tayyorlanmoqda" holati ---- */
  $$("a[data-loading]").forEach((a) => a.addEventListener("click", () => {
    const old = a.innerHTML;
    a.innerHTML = "⏳ " + a.dataset.loading;
    a.setAttribute("disabled", "");
    setTimeout(() => { a.innerHTML = old; a.removeAttribute("disabled"); }, 6000);
  }));
})();
