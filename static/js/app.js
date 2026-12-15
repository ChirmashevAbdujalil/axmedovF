/* IjtimoiyFaollik platformasi — interaktiv qismlar (kutubxonasiz) */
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


  /* ---- Sahifalar tartibini o'zgartirish (sudrash + ↑↓) ---- */
  const list = $("#entries[data-reorder-url]");
  if (list) {
    const status = $("#order-status");
    const csrf = (document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/) || [])[1] || "";
    let hideTimer;
    const say = (text) => {
      if (!status) return;
      status.textContent = text;
      status.classList.remove("hidden");
      clearTimeout(hideTimer);
      hideTimer = setTimeout(() => status.classList.add("hidden"), 2200);
    };
    const cards = () => $$(".entry", list);
    const renumber = () => cards().forEach((c, i) => { const n = c.querySelector(".num"); if (n) n.textContent = i + 1; });
    const save = async () => {
      renumber();
      say("⏳ Saqlanmoqda…");
      try {
        const r = await fetch(list.dataset.reorderUrl, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
          body: JSON.stringify({ ids: cards().map((c) => +c.dataset.id) }),
        });
        const d = await r.json();
        if (!d.ok) throw new Error(d.error || "xato");
        say("✅ Yangi tartib saqlandi");
      } catch (e) {
        say("⛔️ Saqlanmadi: " + e.message);
        setTimeout(() => location.reload(), 1500);
      }
    };

    list.addEventListener("click", (e) => {
      const btn = e.target.closest(".up, .down");
      if (!btn) return;
      const card = btn.closest(".entry");
      if (btn.classList.contains("up") && card.previousElementSibling) card.previousElementSibling.before(card);
      else if (btn.classList.contains("down") && card.nextElementSibling) card.nextElementSibling.after(card);
      else return;
      card.classList.remove("flash"); void card.offsetWidth; card.classList.add("flash");
      btn.focus();
      save();
    });

    let dragged = null;
    const clearMarks = () => cards().forEach((c) => c.classList.remove("drop-before", "drop-after"));
    list.addEventListener("dragstart", (e) => {
      const h = e.target.closest(".handle");
      if (!h) return;
      dragged = h.closest(".entry");
      dragged.classList.add("dragging");
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/plain", dragged.dataset.id);
      e.dataTransfer.setDragImage(dragged, 30, 30);
    });
    list.addEventListener("dragover", (e) => {
      if (!dragged) return;
      const over = e.target.closest(".entry");
      if (!over || over === dragged) return;
      e.preventDefault();
      clearMarks();
      const r = over.getBoundingClientRect();
      over.classList.add(e.clientY < r.top + r.height / 2 ? "drop-before" : "drop-after");
    });
    list.addEventListener("drop", (e) => {
      if (!dragged) return;
      e.preventDefault();
      const over = e.target.closest(".entry");
      if (over && over !== dragged) {
        if (over.classList.contains("drop-before")) over.before(dragged); else over.after(dragged);
        save();
      }
      clearMarks();
    });
    list.addEventListener("dragend", () => { if (dragged) dragged.classList.remove("dragging"); dragged = null; clearMarks(); });

    const target = location.hash && $(location.hash);
    if (target && target.classList.contains("entry")) { target.classList.add("flash"); target.scrollIntoView({ block: "center" }); }
  }

  /* ---- Yuklab olishda "tayyorlanmoqda" holati ---- */
  $$("a[data-loading]").forEach((a) => a.addEventListener("click", () => {
    const old = a.innerHTML;
    a.innerHTML = "⏳ " + a.dataset.loading;
    a.setAttribute("disabled", "");
    setTimeout(() => { a.innerHTML = old; a.removeAttribute("disabled"); }, 6000);
  }));
})();

/* ---------- Hujjatni brauzerda ko'rish: sahifalash va masshtab ---------- */
(() => {
  const viewer = document.getElementById("viewer");
  if (!viewer) return;
  const wraps = [...viewer.querySelectorAll(".sheet-wrap")];
  if (!wraps.length) return;
  const cur = document.getElementById("cur-page");
  const zoomVal = document.getElementById("zoom-val");
  const bar = document.querySelector(".viewer-bar");
  let zoom = 1, manual = false;

  const fitZoom = () => {
    const sheet = wraps[0].querySelector(".sheet");
    const natural = sheet.offsetWidth; // 21cm, transform hisobga olinmaydi
    const box = wraps[0].parentElement; // ko'rish: .viewer, tekshiruv: .sheet-col
    return Math.min(1, (box.clientWidth - 16) / natural);
  };
  const apply = () => {
    wraps.forEach((w) => {
      const sheet = w.querySelector(".sheet");
      w.style.transform = zoom === 1 ? "" : `scale(${zoom})`;
      // transform joy egallamaydi — pastdagi bo'shliqni to'g'rilaymiz
      w.style.marginBottom = zoom === 1 ? "" : `${(zoom - 1) * (sheet.offsetHeight + 30)}px`;
    });
    if (zoomVal) zoomVal.textContent = `${Math.round(zoom * 100)}%`;
  };
  const setZoom = (z) => { zoom = Math.max(0.3, Math.min(2, Math.round(z * 100) / 100)); apply(); };

  setZoom(fitZoom());
  window.addEventListener("resize", () => { if (!manual) setZoom(fitZoom()); });

  const current = () => {
    const top = (bar ? bar.offsetHeight : 0) + 20;
    let idx = 0;
    wraps.forEach((w, i) => { if ((w.closest(".review-item") || w).getBoundingClientRect().top - top <= 40) idx = i; });
    return idx;
  };
  const go = (i) => {
    const w0 = wraps[Math.max(0, Math.min(wraps.length - 1, i))];
    const w = w0.closest(".review-item") || w0;
    const top = w.getBoundingClientRect().top + window.scrollY - (bar ? bar.offsetHeight : 0) - 12;
    window.scrollTo({ top, behavior: "smooth" });
  };
  let ticking = false;
  window.addEventListener("scroll", () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => { if (cur) cur.textContent = current() + 1; ticking = false; });
  }, { passive: true });

  document.querySelectorAll("[data-nav]").forEach((b) =>
    b.addEventListener("click", () => go(current() + Number(b.dataset.nav))));
  document.querySelectorAll("[data-zoom]").forEach((b) =>
    b.addEventListener("click", () => {
      if (b.dataset.zoom === "fit") { manual = false; setZoom(fitZoom()); }
      else { manual = true; setZoom(zoom + Number(b.dataset.zoom)); }
    }));
  document.addEventListener("keydown", (e) => {
    if (e.target.closest("input, textarea, select")) return;
    if (["ArrowRight", "PageDown"].includes(e.key) && !e.shiftKey) { e.preventDefault(); go(current() + 1); }
    if (["ArrowLeft", "PageUp"].includes(e.key)) { e.preventDefault(); go(current() - 1); }
  });
})();

/* ---------- Statistika: filtrlar va grafik tooltiplari ---------- */
(() => {
  document.querySelectorAll("select[data-autosubmit]").forEach((s) =>
    s.addEventListener("change", () => s.form && s.form.submit()));
  const tip = document.getElementById("chart-tip");
  if (!tip) return;
  const show = (el, x, y) => {
    tip.textContent = el.dataset.tip;
    tip.hidden = false;
    const r = tip.getBoundingClientRect();
    let left = x + 14, top = y + 14;
    if (left + r.width > window.innerWidth - 8) left = x - r.width - 14;
    if (top + r.height > window.innerHeight - 8) top = y - r.height - 14;
    tip.style.left = `${Math.max(8, left)}px`;
    tip.style.top = `${Math.max(8, top)}px`;
  };
  const hide = () => { tip.hidden = true; };
  document.addEventListener("mousemove", (e) => {
    const el = e.target.closest("[data-tip]");
    if (el) show(el, e.clientX, e.clientY); else hide();
  });
  document.addEventListener("focusin", (e) => {
    const el = e.target.closest("[data-tip]");
    if (!el) return;
    const r = el.getBoundingClientRect();
    show(el, r.left + Math.min(r.width / 2, 160), r.bottom - 10);
  });
  document.addEventListener("focusout", hide);
  window.addEventListener("scroll", hide, { passive: true });
})();

/* ---------- PWA: service worker va "Telefonga o'rnatish" ---------- */
(() => {
  if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost" || location.hostname === "127.0.0.1")) {
    window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {}));
  }
  const buttons = [...document.querySelectorAll("[data-install]")];
  const standalone = window.matchMedia("(display-mode: standalone)").matches || navigator.standalone;
  if (standalone || !buttons.length) return;
  const ua = navigator.userAgent;
  const isIOS = /iphone|ipad|ipod/i.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const sheet = document.getElementById("ios-install");
  let deferred = null;

  const showButtons = () => buttons.forEach((b) => { b.hidden = false; });
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferred = e;
    showButtons();
  });
  if (isIOS) showButtons(); // iOS'da avtomatik oyna yo'q — yo'riqnoma ko'rsatamiz

  buttons.forEach((b) => b.addEventListener("click", async () => {
    if (deferred) {
      deferred.prompt();
      const { outcome } = await deferred.userChoice;
      deferred = null;
      if (outcome === "accepted") buttons.forEach((x) => { x.hidden = true; });
    } else if (sheet) {
      sheet.hidden = false;
    }
  }));
  if (sheet) sheet.addEventListener("click", (e) => {
    if (e.target === sheet || e.target.closest("[data-close]")) sheet.hidden = true;
  });
  window.addEventListener("appinstalled", () => buttons.forEach((x) => { x.hidden = true; }));
})();

/* ---------- Tekshiruv: rad etishda izoh majburiy, ortga sanash ---------- */
(() => {
  document.querySelectorAll("[data-need-comment]").forEach((btn) =>
    btn.addEventListener("click", (e) => {
      const ta = btn.form.querySelector("textarea[name=comment]");
      if (ta && !ta.value.trim()) {
        e.preventDefault();
        ta.focus();
        ta.classList.add("need");
        ta.placeholder = "Rad etish sababini yozing — talaba nimani tuzatishi kerak?";
      }
    }));
  document.querySelectorAll("[data-countdown]").forEach((el) => {
    const end = new Date(el.dataset.countdown).getTime();
    const tick = () => {
      let s = Math.max(0, Math.floor((end - Date.now()) / 1000));
      if (!s) { location.reload(); return; }
      const d = Math.floor(s / 86400); s %= 86400;
      const h = Math.floor(s / 3600); s %= 3600;
      const m = Math.floor(s / 60);
      el.textContent = (d ? `${d} kun ` : "") + `${h} soat ${m} daqiqa`;
    };
    tick();
    setInterval(tick, 30000);
  });
  const code = document.querySelector(".code-input");
  if (code) code.addEventListener("input", () => {
    const pos = code.selectionStart;
    code.value = code.value.toUpperCase().replace(/[^A-Z0-9]/g, "");
    code.setSelectionRange(pos, pos);
  });
  /* ================= Boshqaruv paneli ================= */
  const toast = (text, kind) => {
    let box = document.querySelector(".toasts");
    if (!box) { box = document.createElement("div"); box.className = "toasts"; document.body.appendChild(box); }
    const t = document.createElement("div");
    t.className = "toast " + (kind || "success");
    t.innerHTML = `<span>${kind === "error" ? "⛔️" : "✅"}</span><div></div><button type="button" aria-label="Yopish">×</button>`;
    t.querySelector("div").textContent = text;
    const close = () => { t.style.opacity = "0"; setTimeout(() => t.remove(), 250); };
    t.querySelector("button").addEventListener("click", close);
    setTimeout(close, 4000);
    box.appendChild(t);
  };

  // Faol/standart almashtirgichlar — sahifani yangilamasdan
  document.querySelectorAll("form[data-switch]").forEach((form) => form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = form.querySelector(".switch");
    btn.classList.add("busy");
    try {
      const res = await fetch(form.action, { method: "POST", body: new FormData(form), headers: { "X-Requested-With": "fetch" } });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.ok) throw new Error(data.error || "Saqlab bo‘lmadi");
      btn.classList.toggle("on", data.value);
      btn.setAttribute("aria-checked", data.value ? "true" : "false");
      toast(data.value ? "Yoqildi" : "O‘chirildi");
      if (data.reload) setTimeout(() => location.reload(), 400);
    } catch (err) {
      toast(err.message, "error");
    } finally {
      btn.classList.remove("busy");
    }
  }));

  // Muhim tugmalarni tasdiqlash (bitta formadagi turli amallar uchun)
  document.querySelectorAll("[data-confirm-click]").forEach((b) => b.addEventListener("click", (e) => {
    if (!confirm(b.dataset.confirmClick)) e.preventDefault();
  }));

  // Muddat: tezkor sana tugmalari
  const pad = (n) => String(n).padStart(2, "0");
  const toLocal = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  const startIn = document.querySelector("#id_review_starts_at");
  const endIn = document.querySelector("#id_review_ends_at");
  document.querySelectorAll("[data-set-start]").forEach((b) => b.addEventListener("click", () => {
    const d = new Date();
    if (b.dataset.setStart === "1") { d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); }
    startIn.value = toLocal(d);
    startIn.dispatchEvent(new Event("change"));
  }));
  document.querySelectorAll("[data-set-end]").forEach((b) => b.addEventListener("click", () => {
    if (!b.dataset.setEnd) { endIn.value = ""; return; }
    const base = startIn.value ? new Date(startIn.value) : new Date();
    base.setDate(base.getDate() + Number(b.dataset.setEnd));
    base.setHours(18, 0, 0, 0);
    endIn.value = toLocal(base);
  }));
  if (startIn && endIn) startIn.addEventListener("change", () => { endIn.min = startIn.value; });

  // Login-parolni nusxalash
  const copy = async (text, el) => {
    try { await navigator.clipboard.writeText(text); toast("Nusxalandi"); }
    catch (_) { if (el) { const r = document.createRange(); r.selectNodeContents(el); getSelection().removeAllRanges(); getSelection().addRange(r); } }
  };
  document.querySelectorAll("[data-copy]").forEach((el) => el.addEventListener("click", () => copy(el.textContent.trim(), el)));
  document.querySelectorAll("[data-copy-all]").forEach((b) => b.addEventListener("click", () => copy(b.dataset.copyAll)));
  /* ================= Statistika ================= */
  // Bo'limlar (tablar)
  document.querySelectorAll("[data-tabs]").forEach((box) => {
    const tabs = box.querySelectorAll("[data-tab]");
    tabs.forEach((t) => t.addEventListener("click", () => {
      tabs.forEach((x) => { x.classList.toggle("active", x === t); x.setAttribute("aria-selected", x === t ? "true" : "false"); });
      box.querySelectorAll("[data-pane]").forEach((p) => { p.hidden = p.dataset.pane !== t.dataset.tab; });
    }));
  });

  // Fakultet o'zgarsa — tyutor/guruh tanlovi tozalanadi (boshqa fakultetniki qolmasin)
  document.querySelectorAll("select[data-reset]").forEach((sel) => sel.addEventListener("change", () => {
    sel.dataset.reset.split(",").forEach((name) => {
      const f = sel.form.querySelector(`[name="${name}"]`);
      if (f) f.disabled = true;
    });
  }, true));

  // Talabalar jadvali: saralash va qidirish
  const stuBox = document.querySelector("[data-students]");
  if (stuBox) {
    const rows = [...stuBox.querySelectorAll("tbody tr[data-n]")];
    const search = stuBox.querySelector(".stu-search");
    const count = stuBox.querySelector(".stu-count");
    const empty = stuBox.querySelector(".stu-empty");
    let mode = "all";
    const tests = {
      all: () => true,
      inactive: (r) => r.dataset.n === "0",
      rejected: (r) => r.dataset.rej !== "0",
      pending: (r) => r.dataset.pend !== "0",
      notg: (r) => r.dataset.tg === "0",
    };
    const apply = () => {
      const q = (search.value || "").trim().toLowerCase();
      let shown = 0;
      rows.forEach((r) => {
        const ok = tests[mode](r) && (!q || r.dataset.q.includes(q));
        r.hidden = !ok;
        if (ok) shown += 1;
      });
      count.textContent = mode === "all" && !q ? "" : `${shown} ta topildi`;
      empty.hidden = shown > 0 || !rows.length;
    };
    const setMode = (m, scroll) => {
      mode = m;
      stuBox.querySelectorAll(".chip[data-student-filter]").forEach((c) => c.classList.toggle("active", c.dataset.studentFilter === m));
      apply();
      if (scroll) stuBox.scrollIntoView({ behavior: "smooth", block: "start" });
    };
    document.querySelectorAll("[data-student-filter]").forEach((b) => b.addEventListener("click", () =>
      setMode(b.dataset.studentFilter, !stuBox.contains(b))));
    search.addEventListener("input", apply);
  }
})();
