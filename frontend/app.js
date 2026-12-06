let appState = null;
const customSelectRegistry = new Map();
let globalSelectListenersBound = false;
let activeStoreCategory = "all";
let currentDetailItemId = null;

const SHOPPER_NAMES = {
  u0: "Aarav",
  u1: "Diya",
  u2: "Rohan",
  u3: "Meera",
  u4: "Kabir",
  u5: "Ananya",
};
const MERCHANT_NAMES = {
  m0: "Beacon Bazaar",
  m1: "Northstar Goods",
  m2: "Crestline Supply",
  m3: "Harbor Craft",
  m4: "Summit Depot",
  m5: "Verde Market",
};

function shopperName(uid) {
  return appState?.users?.[uid]?.name || SHOPPER_NAMES[uid] || uid;
}

function merchantName(mid) {
  const raw = appState?.merchants?.[mid]?.name;
  if (raw && !/^Synthetic seller\s*\d+$/i.test(raw) && raw !== "New independent merchant") {
    return raw;
  }
  return MERCHANT_NAMES[mid] || raw || mid;
}

function cleanProductTitle(name) {
  return String(name || "").replace(/\s*-\s*seller\s*\d+$/i, "");
}

function categoryArtwork(category) {
  const icons = {
    books: `<svg viewBox="0 0 64 64" fill="none" aria-hidden="true">
      <rect x="12" y="12" width="36" height="42" rx="6" fill="#eeeeee" stroke="#333333" stroke-width="2.4"/>
      <path d="M20 12v42" stroke="#333333" stroke-width="2.2"/>
      <rect x="26" y="21" width="15" height="6" rx="2" fill="#333333" fill-opacity="0.22"/>
      <path d="M37 12v14l3.5-2.5L44 26V12" fill="#c8321e"/>
    </svg>`,
    tech: `<svg viewBox="0 0 64 64" fill="none" aria-hidden="true">
      <rect x="10" y="14" width="44" height="28" rx="6" fill="#eeeeee" stroke="#333333" stroke-width="2.4"/>
      <path d="M24 50h16M32 42v8" stroke="#333333" stroke-width="2.4" stroke-linecap="round"/>
      <circle cx="32" cy="28" r="6" fill="#c8321e"/>
      <path d="M22 28h4M38 28h4" stroke="#333333" stroke-width="2.2" stroke-linecap="round"/>
    </svg>`,
    home: `<svg viewBox="0 0 64 64" fill="none" aria-hidden="true">
      <path d="M12 28L32 12l20 16v22a4 4 0 0 1-4 4H16a4 4 0 0 1-4-4V28z" fill="#eeeeee" stroke="#333333" stroke-width="2.4" stroke-linejoin="round"/>
      <rect x="26" y="34" width="12" height="20" rx="2" fill="#c8321e" fill-opacity="0.85"/>
    </svg>`,
    sports: `<svg viewBox="0 0 64 64" fill="none" aria-hidden="true">
      <circle cx="32" cy="32" r="20" fill="#eeeeee" stroke="#333333" stroke-width="2.4"/>
      <path d="M16 24c8 4 24 4 32 0M16 40c8-4 24-4 32 0M32 12v40" stroke="#333333" stroke-width="2" stroke-linecap="round"/>
      <circle cx="32" cy="32" r="4.5" fill="#c8321e"/>
    </svg>`,
  };
  return icons[category] || icons.books;
}

const ITEM_PHOTOS_BY_ID = {
  i000: "https://images.unsplash.com/photo-1511871893393-82e9c16b81e3",
  i001: "https://images.unsplash.com/photo-1574492909706-09f2b2f0d909",
  i100: "https://images.unsplash.com/photo-1544947950-fa07a98d237f",
  i101: "https://images.unsplash.com/photo-1455390582262-044cdead277a",
  i200: "https://images.unsplash.com/photo-1506784983877-45594efa4cbe",
  i201: "https://images.unsplash.com/photo-1512820790803-83ca734da794",
  i300: "https://images.unsplash.com/photo-1524995997946-a1c2e315a42f",
  i301: "https://images.unsplash.com/photo-1586527155101-48f717fe11c9",
  i400: "https://images.unsplash.com/photo-1495446815901-a7297e633e8d",
  i401: "https://images.unsplash.com/photo-1529699211952-734e80c4d42b",
  i010: "https://images.unsplash.com/photo-1564540574859-0dfb63985953",
  i011: "https://images.unsplash.com/photo-1742198865450-cf9ce4335a33",
  i110: "https://images.unsplash.com/photo-1572569511254-d8f925fe2cbb",
  i111: "https://images.unsplash.com/photo-1560671582-7668ca55fdc8",
  i210: "https://images.unsplash.com/photo-1505740420928-5e560c06d30e",
  i211: "https://images.unsplash.com/photo-1547394765-185e1e68f34e",
  i310: "https://images.unsplash.com/photo-1608043152269-423dbba4e7e1",
  i311: "https://images.unsplash.com/photo-1527864550417-7fd91fc51a46",
  i410: "https://images.unsplash.com/photo-1587831990711-23ca6441447b",
  i411: "https://images.unsplash.com/photo-1583394838336-acd977736f90",
  i020: "https://images.unsplash.com/photo-1639917290489-4a4eb2a6aa3a",
  i021: "https://images.unsplash.com/photo-1633354557397-33ee5af54117",
  i120: "https://images.unsplash.com/photo-1571934811356-5cc061b6821f",
  i121: "https://images.unsplash.com/photo-1574266742257-41460b7992ee",
  i220: "https://images.unsplash.com/photo-1594295850094-1add5ccb66f1",
  i221: "https://images.unsplash.com/photo-1559249672-e74704da756f",
  i320: "https://images.unsplash.com/photo-1569428047118-ae9338065103",
  i321: "https://images.unsplash.com/photo-1629949008195-c15c25c5e9e9",
  i420: "https://images.unsplash.com/photo-1579794661617-b65ceb096d2f",
  i421: "https://images.unsplash.com/photo-1767039549826-58890cdccf19",
  i030: "https://images.unsplash.com/photo-1584735935682-2f2b69dff9d2",
  i031: "https://images.unsplash.com/photo-1637157216470-d92cd2edb2e8",
  i130: "https://images.unsplash.com/photo-1632077804406-188472f1a810",
  i131: "https://images.unsplash.com/photo-1605296867304-46d5465a13f1",
  i230: "https://images.unsplash.com/photo-1530915534664-4ac6423816b7",
  i231: "https://images.unsplash.com/photo-1571008887538-b36bb32f4571",
  i330: "https://images.unsplash.com/photo-1554865587-cc3c9088b02f",
  i331: "https://images.unsplash.com/photo-1602143407151-7111542de6e8",
  i430: "https://images.unsplash.com/photo-1544367567-0f2fcb009e0b",
  i431: "https://images.unsplash.com/photo-1599058917212-d750089bc07e",
};

const CATEGORY_FALLBACK_PHOTOS = {
  books: "https://images.unsplash.com/photo-1511871893393-82e9c16b81e3",
  tech: "https://images.unsplash.com/photo-1742198865450-cf9ce4335a33",
  home: "https://images.unsplash.com/photo-1639917290489-4a4eb2a6aa3a",
  sports: "https://images.unsplash.com/photo-1637157216470-d92cd2edb2e8",
};

function productPhotoUrl(item, large = false) {
  const base =
    ITEM_PHOTOS_BY_ID[item.id] ||
    CATEGORY_FALLBACK_PHOTOS[item.category] ||
    CATEGORY_FALLBACK_PHOTOS.books;
  return `${base}?auto=format&fit=crop&w=${large ? 920 : 520}&q=${large ? 84 : 78}`;
}

function productArtwork(item, large = false) {
  const title = cleanProductTitle(item.name);
  const url = productPhotoUrl(item, large);
  return `
    <img
      class="item-photo"
      src="${escapeHtml(url)}"
      alt="${escapeHtml(title)}"
      loading="${large ? "eager" : "lazy"}"
      onerror="this.style.display='none';this.nextElementSibling.style.display='grid'"
    />
    <div class="item-svg-fallback" style="display:none">${categoryArtwork(item.category)}</div>
  `;
}

function syncCustomSelect(selectEl) {
  const entry = customSelectRegistry.get(selectEl);
  if (!entry) return;
  const { labelEl, menuEl, wrapper } = entry;
  const options = Array.from(selectEl.options);
  const currentVal = selectEl.value;
  const selectedOpt = options.find((o) => o.value === currentVal) || options[0];
  labelEl.textContent = selectedOpt ? selectedOpt.textContent : "";

  menuEl.innerHTML = options
    .filter((opt) => !opt.disabled)
    .map((opt) => {
      const isSelected = opt.value === (selectedOpt ? selectedOpt.value : "");
      return `
        <button type="button" class="custom-select-option ${isSelected ? "selected" : ""}" data-value="${escapeHtml(opt.value)}" role="option" aria-selected="${isSelected}">
          <span>${escapeHtml(opt.textContent)}</span>
        </button>
      `;
    })
    .join("");

  menuEl.querySelectorAll(".custom-select-option").forEach((optBtn) => {
    optBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const nextVal = optBtn.dataset.value;
      const changed = selectEl.value !== nextVal;
      selectEl.value = nextVal;
      wrapper.classList.remove("open");
      syncCustomSelect(selectEl);
      if (changed) {
        selectEl.dispatchEvent(new Event("change", { bubbles: true }));
      }
    });
  });
}

function syncAllCustomSelects() {
  customSelectRegistry.forEach((_, selectEl) => syncCustomSelect(selectEl));
}

function enhanceSelects() {
  document.querySelectorAll("select").forEach((selectEl) => {
    if (customSelectRegistry.has(selectEl)) return;
    selectEl.classList.add("native-select-hidden");
    const wrapper = document.createElement("div");
    wrapper.className = "custom-select";

    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "custom-select-trigger";
    trigger.setAttribute("aria-haspopup", "listbox");
    trigger.innerHTML = `
      <span class="custom-select-label"></span>
      <svg class="custom-select-chevron" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
        <path stroke-linecap="round" stroke-linejoin="round" d="M6 9l6 6 6-6"/>
      </svg>
    `;

    const menuEl = document.createElement("div");
    menuEl.className = "custom-select-menu";
    menuEl.setAttribute("role", "listbox");

    selectEl.parentNode.insertBefore(wrapper, selectEl.nextSibling);
    wrapper.appendChild(trigger);
    wrapper.appendChild(menuEl);

    const labelEl = trigger.querySelector(".custom-select-label");
    customSelectRegistry.set(selectEl, { wrapper, trigger, labelEl, menuEl });

    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      const wasOpen = wrapper.classList.contains("open");
      document.querySelectorAll(".custom-select.open").forEach((el) => el.classList.remove("open"));
      if (!wasOpen) {
        syncCustomSelect(selectEl);
        wrapper.classList.add("open");
        menuEl.scrollIntoView({ block: "nearest" });
      }
    });

    const observer = new MutationObserver(() => syncCustomSelect(selectEl));
    observer.observe(selectEl, { childList: true });
    selectEl.addEventListener("change", () => syncCustomSelect(selectEl));
    syncCustomSelect(selectEl);
  });

  if (!globalSelectListenersBound) {
    globalSelectListenersBound = true;
    document.addEventListener("click", () => {
      document.querySelectorAll(".custom-select.open").forEach((el) => el.classList.remove("open"));
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        document.querySelectorAll(".custom-select.open").forEach((el) => el.classList.remove("open"));
      }
    });
  }
}

async function api(url, options = {}) {
  const res = await fetch(url, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: res.statusText }));
    const err = new Error(errBody.detail || "Request failed");
    err.status = res.status;
    throw err;
  }
  return res.json();
}

function activeUserId() {
  return appState?.auth?.authenticated && appState?.auth?.user ? appState.auth.user.user_id : null;
}

function activeUser() {
  const uid = activeUserId();
  return uid && appState?.users?.[uid] ? appState.users[uid] : null;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function badgeClassForStatus(status) {
  if (["satisfied", "balanced", "ok"].includes(status)) return "badge-success";
  if (["tradeoff", "watch", "information_action"].includes(status)) return "badge-warn";
  if (["infeasible", "imbalanced", "error"].includes(status)) return "badge-err";
  return "badge-info";
}

function switchTab(tabName) {
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
}

function setupTabs() {
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
  document.getElementById("brand-home").addEventListener("click", () => {
    switchTab("chat");
    closeProductDetail();
  });
}

function renderTopStatus() {
  if (!appState) return;
  const llm = appState.llm_status;
  const llmPill = document.getElementById("pill-llm");
  const llmText = document.getElementById("pill-llm-text");
  llmText.textContent = llm.live_llm_enabled ? `Assistant: ${llm.active_provider}` : "Assistant: built-in";
  llmPill.classList.toggle("live", Boolean(llm.live_llm_enabled));

  const settingsPill = document.getElementById("settings-llm-pill");
  settingsPill.textContent = llm.active_provider;
  settingsPill.className = `badge ${llm.live_llm_enabled ? "badge-success" : "badge-info"}`;
}

function renderUserControls() {
  const categories = appState?.categories || [];
  const catOptions = categories.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
  document.getElementById("ctrl-declared").innerHTML = catOptions;
  const regCategory = document.getElementById("reg-category");
  if (regCategory && catOptions) {
    regCategory.innerHTML = catOptions;
  }

  const states = appState?.states || [];
  const stateOptions = states.map((s) => `<option value="${escapeHtml(s)}">${escapeHtml(s)}</option>`).join("");
  const ctrlRegion = document.getElementById("ctrl-region");
  if (ctrlRegion && stateOptions) {
    const prevCtrl = ctrlRegion.value;
    ctrlRegion.innerHTML = stateOptions;
    if (states.includes(prevCtrl)) ctrlRegion.value = prevCtrl;
  }
  const regRegion = document.getElementById("reg-region");
  if (regRegion && stateOptions) {
    const prevReg = regRegion.value;
    regRegion.innerHTML = `<option value="" disabled ${states.includes(prevReg) ? "" : "selected"}>Select your state</option>${stateOptions}`;
    if (states.includes(prevReg)) regRegion.value = prevReg;
  }

  document.getElementById("ctrl-allow-cats").innerHTML = categories
    .map(
      (c) =>
        `<label class="chip-check"><input type="checkbox" value="${escapeHtml(c)}" class="allow-cat-cb" /> ${escapeHtml(c)}</label>`
    )
    .join("");

  renderDemoAccountChips();
  syncAuthUI();
}

function renderDemoAccountChips() {
  const wrap = document.getElementById("auth-demo-chips");
  if (!wrap) return;
  const list =
    appState?.auth?.demo_accounts && appState.auth.demo_accounts.length
      ? appState.auth.demo_accounts
      : Object.entries(SHOPPER_NAMES).map(([uid, name]) => ({
          username: name.toLowerCase(),
          name,
          user_id: uid,
        }));
  wrap.innerHTML = list
    .map(
      (acc) =>
        `<button type="button" class="chip-btn demo-login-chip" data-username="${escapeHtml(acc.username)}">${escapeHtml(acc.name)} (@${escapeHtml(acc.username)})</button>`
    )
    .join("");
  wrap.querySelectorAll(".demo-login-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      const uname = btn.dataset.username;
      document.getElementById("login-username").value = uname;
      document.getElementById("login-password").value = "demo123";
      performLogin(uname, "demo123");
    });
  });
}

function syncAuthUI() {
  const authUser = appState?.auth?.authenticated ? appState.auth.user : null;
  const topGuest = document.getElementById("auth-topbar-guest");
  const topUser = document.getElementById("auth-topbar-user");
  const topPill = document.getElementById("auth-user-pill");
  const sideGuest = document.getElementById("sidebar-auth-guest");
  const sideUser = document.getElementById("sidebar-user-profile");
  const sideHeading = document.getElementById("sidebar-heading");
  const reopenSummary = document.getElementById("reopen-shopper-summary");

  if (topGuest) topGuest.hidden = Boolean(authUser);
  if (topUser) topUser.hidden = !authUser;
  if (topPill && authUser) {
    topPill.textContent = authUser.name || `@${authUser.username}`;
    topPill.title = `${authUser.name} (@${authUser.username})`;
  }
  if (sideGuest) sideGuest.hidden = Boolean(authUser);
  if (sideUser) sideUser.hidden = !authUser;
  const profGuest = document.getElementById("profile-guest");
  const profUser = document.getElementById("profile-user");
  if (profGuest) profGuest.hidden = Boolean(authUser);
  if (profUser) profUser.hidden = !authUser;
  if (sideHeading) sideHeading.textContent = authUser ? "Filters" : "Account";

  if (!authUser) {
    if (reopenSummary) {
      reopenSummary.textContent = "";
    }
    syncAllCustomSelects();
    return;
  }

  const displayName = authUser.name || shopperName(authUser.user_id);
  document.getElementById("account-display-name").textContent = displayName;
  document.getElementById("account-username").textContent = `@${authUser.username}`;
  const avatarEl = document.getElementById("account-avatar");
  if (avatarEl) {
    avatarEl.textContent = String(displayName || "U").trim().charAt(0).toUpperCase();
  }
  const setText = (id, value) => {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
  };
  setText("cred-username", authUser.username);
  setText("cred-id", authUser.user_id);
  syncActiveUserSidebar();
}

function syncActiveUserSidebar() {
  const uid = activeUserId();
  const user = activeUser();
  if (!uid || !user) return;

  document.getElementById("ctrl-budget").value = user.budget;
  document.getElementById("ctrl-region").value = user.region;
  document.getElementById("ctrl-declared").value = user.declared_category;
  document.querySelectorAll(".allow-cat-cb").forEach((cb) => {
    cb.checked = user.allowed_categories.includes(cb.value);
  });

  document.getElementById("user-persona-box").innerHTML = `
    <div class="profile-row"><span>State</span><strong>${escapeHtml(user.region)}</strong></div>
    <div class="profile-row"><span>Item budget</span><strong>${user.budget}</strong></div>
    <div class="profile-row"><span>Main interest</span><strong class="cap">${escapeHtml(user.declared_category)}</strong></div>
    <div class="profile-row"><span>Satisfaction</span><strong>${(user.satisfaction * 100).toFixed(0)}%</strong></div>
    <div class="profile-row"><span>Shopping style</span><strong class="cap">${escapeHtml(user.persona.decision_style.replace(/_/g, " "))}</strong></div>
  `;

  const reopenSummary = document.getElementById("reopen-shopper-summary");
  if (reopenSummary) {
    reopenSummary.textContent = "";
  }

  document.getElementById("user-beliefs-bars").innerHTML = appState.categories
    .map((cat) => {
      const b = user.beliefs[cat];
      const pct = Math.round(b.mean * 100);
      const label = cat.charAt(0).toUpperCase() + cat.slice(1);
      return `
        <div class="bar-row">
          <div class="bar-label">
            <span>${escapeHtml(label)}</span>
            <span>${pct}%</span>
          </div>
          <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
        </div>
      `;
    })
    .join("");
  syncAllCustomSelects();
}

function formatDeliveryCoverage(regions, userState = null) {
  const list = Array.isArray(regions) ? regions : [];
  const totalStates = appState?.states?.length || 29;
  if (list.length >= totalStates) {
    return userState ? `All India (incl. ${userState})` : "All India";
  }
  if (userState) {
    return list.includes(userState)
      ? `Deliverable to ${userState} (${list.length} states)`
      : `Unavailable in ${userState} (${list.length} states)`;
  }
  return list.length <= 3 ? list.join(", ") : `${list.length} states`;
}

function itemAvailabilityTag(item, user) {
  if (item.stock <= 0) return { label: "Out of stock", cls: "badge-err" };
  if (!user) return null;
  if (!item.regions.includes(user.region)) return { label: `No delivery to ${user.region}`, cls: "badge-warn" };
  if (item.price > user.budget) return { label: `Over ${user.budget} budget`, cls: "badge-neutral" };
  if (user.allowed_categories.length && !user.allowed_categories.includes(item.category)) {
    return { label: "Outside filter", cls: "badge-neutral" };
  }
  return null;
}

function renderStoreCategoryPills() {
  const container = document.getElementById("store-category-tabs");
  const cats = ["all", ...(appState?.categories || [])];
  container.innerHTML = cats
    .map(
      (c) =>
        `<button type="button" class="cat-pill ${activeStoreCategory === c ? "active" : ""}" data-cat="${escapeHtml(c)}">${
          c === "all" ? "All Products" : escapeHtml(c)
        }</button>`
    )
    .join("");
  container.querySelectorAll(".cat-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeStoreCategory = btn.dataset.cat;
      renderStoreCategoryPills();
      renderStoreCatalogGrid();
    });
  });
}

function renderStoreCatalogGrid() {
  if (!appState) return;
  const user = activeUser();
  const query = (document.getElementById("store-search-input").value || "").trim().toLowerCase();
  const sortBy = document.getElementById("store-sort").value;

  let items = appState.items.filter((i) => {
    if (activeStoreCategory !== "all" && i.category !== activeStoreCategory) return false;
    if (query) {
      const mName = merchantName(i.merchant).toLowerCase();
      const title = cleanProductTitle(i.name).toLowerCase();
      if (!title.includes(query) && !i.category.includes(query) && !mName.includes(query)) return false;
    }
    return true;
  });

  if (sortBy === "price-asc") items.sort((a, b) => a.price - b.price);
  else if (sortBy === "price-desc") items.sort((a, b) => b.price - a.price);
  else if (sortBy === "popular") items.sort((a, b) => b.popularity - a.popularity);
  else items.sort((a, b) => a.id.localeCompare(b.id));

  document.getElementById("store-catalog-count").textContent = `${items.length} products available to browse`;
  document.getElementById("store-catalog-grid").innerHTML = items.length
    ? items
        .map((item) => {
          const title = cleanProductTitle(item.name);
          const seller = merchantName(item.merchant);
          const avail = itemAvailabilityTag(item, user);
          const badgeHtml = item.promo_label
            ? `<span class="badge badge-warn item-thumb-badge">${escapeHtml(item.promo_label)}</span>`
            : avail
            ? `<span class="badge ${avail.cls} item-thumb-badge">${escapeHtml(avail.label)}</span>`
            : "";
          return `
            <article class="item-card" onclick="openProductDetail('${escapeHtml(item.id)}')">
              <div class="item-thumb">
                ${productArtwork(item)}
                <span class="item-cat-chip">${escapeHtml(item.category)}</span>
                ${badgeHtml}
              </div>
              <div class="item-card-body">
                <div class="item-eyebrow">${escapeHtml(seller)}</div>
                <div class="item-head">
                  <div class="item-title">${escapeHtml(title)}</div>
                  <div class="item-price">${item.price.toFixed(2)}</div>
                </div>
                <div class="item-sub">
                  <span>${item.stock} in stock</span>
                                    <span>popularity ${item.popularity}</span>
                </div>
              </div>
            </article>
          `;
        })
        .join("")
    : `<p class="muted">No products match that filter.</p>`;
}

function shopperReasonText(item, rawExp, favorite, budget, isLiveLlm) {
  if (isLiveLlm && rawExp && !rawExp.includes("Graph path:")) {
    return rawExp;
  }
  const base =
    item.category === favorite
      ? `Matches your interest in ${item.category} within your ${budget.toFixed(0)} budget.`
      : `Adds fresh ${item.category} variety within your ${budget.toFixed(0)} budget.`;
  return item.promo_label ? `${base} Includes ${item.promo_label}.` : base;
}

function renderChatResult(data, showBanner = true) {
  const dec = data.decision;
  const exp = data.explanation;
  const uid = activeUserId() || "u0";
  const user = appState.users[uid];
  const isLiveLlm = exp.generation_mode && exp.generation_mode !== "structured_fallback";

  const area = document.getElementById("chat-response-area");
  if (showBanner) {
    const clarHtml = exp.clarification_question
      ? `<div class="clarification-box"><strong>Quick question:</strong> ${escapeHtml(exp.clarification_question)}</div>`
      : "";

    let summaryTitle = "Top picks for you";
    let summaryBody = `Showing ${dec.items.length} available options deliverable to ${user.region} within your ${user.budget.toFixed(0)} budget.`;
    if (isLiveLlm) {
      summaryTitle = exp.headline;
      summaryBody = exp.overall_reasoning;
    } else if (dec.status === "information_action") {
      summaryTitle = dec.intent === "ask_preference" ? "Let's narrow it down" : "Taking a quick breather";
      summaryBody = "Tell us a category or price limit you'd like to explore next.";
    } else if (!dec.items.length) {
      summaryTitle = "No products match these filters";
      summaryBody = `Nothing currently fits a ${user.budget.toFixed(0)} budget in ${user.region}. Try adjusting your budget or categories.`;
    } else {
      const strategyTag =
        {
          popular: "popular favorites",
          personalized: "your best matches",
          diverse: "a balanced mix across categories",
          fair: "a mix highlighting smaller sellers",
          explore: "new discoveries to explore",
        }[dec.strategy] || "tailored picks";
      summaryTitle = `Top ${dec.items.length} picks for ${shopperName(uid)}`;
      summaryBody = `Curated as ${strategyTag}, deliverable to ${user.region} under ${user.budget.toFixed(0)}.`;
    }

    area.style.display = "block";
    area.innerHTML = `
      <div class="card-top" style="margin-bottom:6px">
        <h2>${escapeHtml(summaryTitle)}</h2>
        <span id="chat-feedback-note" class="badge badge-neutral" style="display:none"></span>
      </div>
      <p class="muted">${escapeHtml(summaryBody)}</p>
      ${clarHtml}
    `;
  } else {
    area.style.display = "none";
  }

  document.getElementById("rec-shelf-subtitle").textContent = `Tailored for ${shopperName(uid)} (${dec.strategy})`;

  const cardsWrap = document.getElementById("slate-cards");
  if (!dec.items.length) {
    cardsWrap.innerHTML = `<p class="muted">No products satisfied the current filters. Try browsing all items below or adjusting your budget.</p>`;
  } else {
    const itemsById = Object.fromEntries(appState.items.map((i) => [i.id, i]));
    const favorite = dec.favorite_category || user.declared_category;
    cardsWrap.innerHTML = dec.items
      .map((iid, idx) => {
        const item = itemsById[iid];
        const sellerName = merchantName(item.merchant);
        const cleanTitle = cleanProductTitle(item.name);
        const reason = shopperReasonText(item, exp.item_explanations[iid], favorite, user.budget, isLiveLlm);
        const rightTag = item.promo_label
          ? `<span class="badge badge-warn item-thumb-badge">${escapeHtml(item.promo_label)}</span>`
          : `<span class="badge badge-info item-thumb-badge">Recommended</span>`;
        return `
          <article class="item-card" onclick="openProductDetail('${escapeHtml(iid)}')">
            <div class="item-thumb">
              ${productArtwork(item)}
              <span class="item-cat-chip">${escapeHtml(item.category)}</span>
              ${rightTag}
            </div>
            <div class="item-card-body">
              <div class="item-eyebrow">${escapeHtml(sellerName)}</div>
              <div class="item-head">
                <div class="item-title">${escapeHtml(cleanTitle)}</div>
                <div class="item-price">${item.price.toFixed(2)}</div>
              </div>
              <p class="item-explain">${escapeHtml(reason)}</p>
              <div class="fb-bar" onclick="event.stopPropagation()">
                <button class="btn btn-sm btn-primary" onclick="sendFeedback('${iid}','purchase')">Buy</button>
                <button class="btn btn-sm btn-secondary" onclick="sendFeedback('${iid}','like')">Like</button>
                <button class="btn btn-sm btn-outline" onclick="openProductDetail('${escapeHtml(iid)}')">Details</button>
              </div>
            </div>
          </article>
        `;
      })
      .join("");
  }

  updateTraceTab(data, dec, exp);
}

function updateTraceTab(data, dec, exp) {
  const renderChain = (steps) =>
    `<div class="step-chain">${steps
      .map((s) => `<span class="step-pill">${escapeHtml(s)}</span>`)
      .join('<span class="step-sep">/</span>')}</div>`;

  const slate = dec.slate || {};
  const plan = dec.plan || {};
  const rej =
    Object.entries(slate.rejected || {})
      .map(([k, v]) => `${escapeHtml(k)}: ${v}`)
      .join(", ") || "none";
  const pathList = Object.entries(dec.paths || {})
    .map(([id, p]) => `<div style="margin-bottom:6px"><code>${escapeHtml(id)}</code>${renderChain(p)}</div>`)
    .join("");
  const beliefRows = dec.items
    .map((iid) => {
      const p = dec.predictions[iid] || {};
      return `
        <tr>
          <td><code>${escapeHtml(iid)}</code></td>
          <td>${((p.purchase_probability || 0) * 100).toFixed(1)}%</td>
          <td>${(p.preference || 0).toFixed(3)} +/- ${(p.uncertainty || 0).toFixed(3)}</td>
          <td>${(p.reliability || 0).toFixed(3)}</td>
          <td>${(p.quality || 0).toFixed(3)}</td>
        </tr>
      `;
    })
    .join("");

  const traceBadge = document.getElementById("trace-status-badge");
  traceBadge.textContent = `${dec.status} - ${dec.strategy}`;
  traceBadge.className = `badge ${badgeClassForStatus(dec.status)}`;

  const cleanLog = (line) =>
    String(line)
      .replace(/\s*->\s*/g, " - ")
      .replace(/Modules 1-4 pipeline:/i, "Pipeline:");

  const inspector = document.getElementById("inspector-content");
  inspector.className = "inspector-grid";
  inspector.innerHTML = `
    <div class="trace-panel">
      <h3 class="section-title">Graph Search &amp; Soft CSP</h3>
      <dl class="kv-list">
        <dt>Status</dt><dd>${escapeHtml(dec.status)}</dd>
        <dt>Pool / Explored</dt><dd>${slate.pool_size ?? 0} / ${slate.explored ?? 0}</dd>
        <dt>Hard Filtered</dt><dd>${rej}</dd>
        <dt>Soft Trade-offs</dt><dd>${(slate.explanations || []).join("; ") || "All targets satisfied"}</dd>
        <dt>Graph Paths</dt><dd>${pathList || "-"}</dd>
      </dl>
    </div>
    <div class="trace-panel">
      <h3 class="section-title">Campaign Plan &amp; RL Policy</h3>
      <dl class="kv-list">
        <dt>Campaign Intent</dt><dd>${escapeHtml(dec.intent)}</dd>
        <dt>Plan Sequence</dt><dd>${renderChain(plan.actions && plan.actions.length ? plan.actions : [dec.intent])}</dd>
        <dt>Replan Reasons</dt><dd>${escapeHtml((plan.reasons || []).join(", ") || "steady_state")}</dd>
        <dt>RL State Key</dt><dd><code>${escapeHtml(dec.state)}</code></dd>
        <dt>Chosen Strategy</dt><dd>${escapeHtml(dec.strategy)}</dd>
      </dl>
    </div>
    <div class="trace-panel">
      <h3 class="section-title">Multi-Agent Coordination</h3>
      <dl class="kv-list">
        <dt>Parser Mode</dt><dd>${escapeHtml(data.parsed_request?.parser_mode || "-")}</dd>
        <dt>Gen Mode</dt><dd>${escapeHtml(exp.generation_mode || "-")}</dd>
      </dl>
      <ul style="margin:10px 0 0;padding-left:16px;color:var(--text-secondary)">
        ${(data.coordination_log || []).map((l) => `<li>${escapeHtml(cleanLog(l))}</li>`).join("")}
      </ul>
    </div>
    ${
      dec.items.length
        ? `<div class="trace-panel wide">
            <h3 class="section-title">Bayesian Preference &amp; Trust Estimates</h3>
            <div class="table-wrap" style="margin-top:6px">
              <table>
                <thead><tr><th>Item</th><th>Est. Purchase</th><th>Preference (mean +/- std)</th><th>Merchant Rel</th><th>Claim Quality</th></tr></thead>
                <tbody>${beliefRows}</tbody>
              </table>
            </div>
          </div>`
        : ""
    }
  `;
}

async function openProductDetail(itemId) {
  currentDetailItemId = itemId;
  const uid = activeUserId();
  const user = activeUser();

  let detail = null;
  try {
    const qs = uid ? `?user_id=${encodeURIComponent(uid)}` : "";
    detail = await api(`/api/item/${encodeURIComponent(itemId)}${qs}`);
  } catch {
    const item = appState.items.find((i) => i.id === itemId);
    if (!item) return;
    const related = appState.items
      .filter((other) => other.id !== itemId && !itemAvailabilityTag(other, user))
      .slice(0, 4)
      .map((other) => ({ ...other, merchant_name: merchantName(other.merchant) }));
    detail = {
      item: { ...item, merchant_name: merchantName(item.merchant) },
      prediction: { reliability: item.merchant_reliability, quality: item.claimed_quality },
      ineligible_reasons: user && itemAvailabilityTag(item, user) ? [itemAvailabilityTag(item, user).label] : [],
      reviews: [],
      related_items: related,
    };
  }

  switchTab("chat");
  document.getElementById("store-list-view").style.display = "none";
  document.getElementById("product-detail-view").style.display = "block";
  renderProductDetail(detail);
  window.scrollTo({ top: 0, behavior: "smooth" });
}
window.openProductDetail = openProductDetail;

function closeProductDetail() {
  currentDetailItemId = null;
  document.getElementById("product-detail-view").style.display = "none";
  document.getElementById("store-list-view").style.display = "block";
}

function renderProductDetail(detail) {
  const item = detail.item;
  const uid = activeUserId();
  const shopper = activeUser();
  const title = cleanProductTitle(item.name);
  const seller = merchantName(item.merchant);
  const rel = ((detail.prediction?.reliability ?? item.merchant_reliability ?? 0.6) * 100).toFixed(0);
  const regionsText = formatDeliveryCoverage(item.regions, shopper ? shopper.region : null);
  const promoHtml = item.promo_label ? `<span class="badge badge-warn">${escapeHtml(item.promo_label)}</span>` : "";
  const ineligibleHtml =
    detail.ineligible_reasons && detail.ineligible_reasons.length
      ? `<div class="detail-notice">Not eligible for current shopper filters: <strong>${escapeHtml(detail.ineligible_reasons.join(", "))}</strong>.</div>`
      : "";

  document.getElementById("detail-breadcrumb").textContent = `${item.category.toUpperCase()} / ${title}`;
  const shopperPill = document.getElementById("detail-shopper-pill");
  if (shopperPill) {
    if (shopper && uid) {
      shopperPill.textContent = `Signed in as ${shopperName(uid)}`;
      shopperPill.style.cursor = "default";
      shopperPill.onclick = null;
    } else {
      shopperPill.textContent = "Not signed in";
      shopperPill.style.cursor = "pointer";
      shopperPill.onclick = () => openAuthModal("login", "Sign in to see personalized eligibility and shop.");
    }
  }

  const reviewsHtml =
    detail.reviews && detail.reviews.length
      ? detail.reviews
          .map((r) => {
            const stars = Math.max(1, Math.min(5, Math.round(r.rating * 5)));
            return `
              <div class="review-card">
                <div class="review-head">
                  <strong>${escapeHtml(shopperName(r.user_id))} - ${stars} out of 5</strong>
                  <span>${r.verified ? `<span class="badge badge-success">Verified</span>` : ""}</span>
                </div>
                <p class="muted">${escapeHtml(r.comment || (r.rating >= 0.6 ? "Satisfied with quality and delivery." : "Reported quality or fulfillment issue."))}</p>
              </div>
            `;
          })
          .join("")
      : `<p class="muted">No reviews yet. Be the first shopper to review this item.</p>`;

  const relatedHtml =
    detail.related_items && detail.related_items.length
      ? detail.related_items
          .map(
            (relItem) => `
          <article class="item-card" onclick="openProductDetail('${escapeHtml(relItem.id)}')">
            <div class="item-thumb">
              ${productArtwork(relItem)}
              <span class="item-cat-chip">${escapeHtml(relItem.category)}</span>
            </div>
            <div class="item-card-body">
              <div class="item-eyebrow">${escapeHtml(merchantName(relItem.merchant))}</div>
              <div class="item-head">
                <div class="item-title">${escapeHtml(cleanProductTitle(relItem.name))}</div>
                <div class="item-price">${relItem.price.toFixed(2)}</div>
              </div>
              <div class="item-sub"><span>${relItem.stock} in stock</span></div>
            </div>
          </article>
        `
          )
          .join("")
      : `<p class="muted">No similar eligible items found for current filters.</p>`;

  document.getElementById("product-detail-body").innerHTML = `
    <div class="card">
      <div class="detail-hero">
        <div class="detail-showcase">
          ${productArtwork(item, true)}
          ${item.promo_label ? `<span class="badge badge-warn item-thumb-badge">${escapeHtml(item.promo_label)}</span>` : ""}
        </div>
        <div>
          <div class="item-eyebrow">${escapeHtml(item.category)} - Sold by ${escapeHtml(seller)}</div>
          <h2 class="detail-title">${escapeHtml(title)}</h2>
          <div class="detail-price-row">
            <span class="detail-price">${item.price.toFixed(2)}</span>
            ${promoHtml}
            <span class="badge ${item.stock > 0 ? "badge-success" : "badge-err"}">${item.stock > 0 ? `${item.stock} in stock` : "Out of stock"}</span>
          </div>
          <p class="muted">
            Offered by <strong>${escapeHtml(seller)}</strong> (listing version v${item.description_version}) with ${rel}% observed fulfillment reliability.
          </p>

          <div class="detail-meta-grid">
            <div class="detail-stat">
              <div class="detail-stat-label">Delivery</div>
              <div class="detail-stat-val">${escapeHtml(regionsText)}</div>
            </div>
            <div class="detail-stat">
              <div class="detail-stat-label">Seller Trust</div>
              <div class="detail-stat-val">${rel}% reliable</div>
            </div>
            <div class="detail-stat">
              <div class="detail-stat-label">Popularity</div>
              <div class="detail-stat-val">${item.popularity} interactions</div>
            </div>
          </div>

          ${ineligibleHtml}

          <div class="detail-actions">
            <button class="btn btn-primary" ${item.stock <= 0 ? "disabled" : ""} onclick="sendDetailFeedback('${escapeHtml(item.id)}','purchase')">Buy Now</button>
            <button class="btn btn-secondary" ${item.stock <= 0 ? "disabled" : ""} onclick="sendDetailFeedback('${escapeHtml(item.id)}','purchase',true)">Buy as Gift</button>
            <button class="btn btn-outline" onclick="sendDetailFeedback('${escapeHtml(item.id)}','like')">Like</button>
            <button class="btn btn-outline" onclick="sendDetailFeedback('${escapeHtml(item.id)}','reject')">Not Interested</button>
          </div>
          <div id="detail-feedback-toast" class="detail-toast" style="display:none"></div>
        </div>
      </div>
    </div>

    <div class="card reviews-section">
      <div class="card-top">
        <h2>Customer Reviews</h2>
        <span class="badge badge-neutral">${detail.reviews ? detail.reviews.length : 0} reviews</span>
      </div>
      <form id="detail-review-form" class="review-form" onsubmit="submitDetailReview(event, '${escapeHtml(item.id)}')">
        <select id="detail-review-rating">
          <option value="0.95">5 out of 5</option>
          <option value="0.80">4 out of 5</option>
          <option value="0.60">3 out of 5</option>
          <option value="0.35">2 out of 5</option>
          <option value="0.15">1 out of 5</option>
        </select>
        <input id="detail-review-text" type="text" class="store-search" style="width:100%" placeholder="Write a review (low ratings prompt a seller response & offer)..." />
        <button type="submit" class="btn btn-secondary">Post Review</button>
      </form>
      <div class="review-list">${reviewsHtml}</div>
    </div>

    <div class="shelf-header" style="margin-top:24px">
      <h2>Similar &amp; Recommended</h2>
    </div>
    <div class="catalog-grid">${relatedHtml}</div>
  `;
  enhanceSelects();
}

async function sendDetailFeedback(itemId, kind, gift = false) {
  const uid = activeUserId();
  if (!uid) {
    openAuthModal("login", "Sign in or create an account to purchase items or save preferences.");
    return;
  }
  try {
    const res = await api("/api/feedback", {
      method: "POST",
      body: JSON.stringify({ user_id: uid, item_id: itemId, kind, gift }),
    });
    appState = res.state;
    renderTopStatus();
    syncAuthUI();
    renderStoreCatalogGrid();
    renderCatalogTable();
    renderFairnessAudit();
    await openProductDetail(itemId);
    const toast = document.getElementById("detail-feedback-toast");
    if (toast) {
      toast.style.display = "block";
      toast.textContent = `Saved ${kind}${gift ? " (gift)" : ""} - Satisfaction updated to ${(res.user_satisfaction * 100).toFixed(0)}%.`;
    }
  } catch (err) {
    alert(err.message);
  }
}
window.sendDetailFeedback = sendDetailFeedback;

async function submitDetailReview(event, itemId) {
  event.preventDefault();
  const uid = activeUserId();
  if (!uid) {
    openAuthModal("login", "Sign in or create an account to post a customer review.");
    return;
  }
  const rating = Number(document.getElementById("detail-review-rating").value);
  const reviewText = document.getElementById("detail-review-text").value.trim();
  try {
    const res = await api("/api/feedback", {
      method: "POST",
      body: JSON.stringify({ user_id: uid, item_id: itemId, kind: "review", rating, review_text: reviewText }),
    });
    appState = res.state;
    renderTopStatus();
    syncAuthUI();
    renderStoreCatalogGrid();
    renderCatalogTable();
    renderFairnessAudit();
    await openProductDetail(itemId);
    const toast = document.getElementById("detail-feedback-toast");
    if (toast) {
      toast.style.display = "block";
      const extra = res.merchant_report.actions.length ? ` - ${res.merchant_report.summary}` : "";
      toast.textContent = `Review posted${extra}`;
    }
  } catch (err) {
    alert(err.message);
  }
}
window.submitDetailReview = submitDetailReview;

async function sendFeedback(itemId, kind, gift = false, rating = null) {
  const uid = activeUserId();
  if (!uid) {
    openAuthModal("login", "Sign in or create an account to buy or like products.");
    return;
  }
  try {
    const res = await api("/api/feedback", {
      method: "POST",
      body: JSON.stringify({ user_id: uid, item_id: itemId, kind, gift, rating }),
    });
    appState = res.state;
    renderTopStatus();
    syncAuthUI();
    renderStoreCatalogGrid();
    renderCatalogTable();
    renderFairnessAudit();
    const noteEl = document.getElementById("chat-feedback-note");
    if (noteEl) {
      noteEl.style.display = "inline-flex";
      noteEl.className = "badge badge-success";
      noteEl.textContent = `Saved ${kind} - Satisfaction ${(res.user_satisfaction * 100).toFixed(0)}%`;
    }
  } catch (err) {
    alert(err.message);
  }
}
window.sendFeedback = sendFeedback;

function renderGuestRecommendedShelf() {
  if (!appState) return;
  document.getElementById("chat-response-area").style.display = "none";
  document.getElementById("rec-shelf-subtitle").textContent = "Popular highlights - Sign in for personalized picks";
  const topItems = appState.items
    .filter((i) => i.stock > 0)
    .slice()
    .sort((a, b) => b.popularity - a.popularity || a.price - b.price)
    .slice(0, 3);
  document.getElementById("slate-cards").innerHTML = topItems
    .map((item) => {
      const sellerName = merchantName(item.merchant);
      const cleanTitle = cleanProductTitle(item.name);
      const promoTag = item.promo_label
        ? `<span class="badge badge-warn item-thumb-badge">${escapeHtml(item.promo_label)}</span>`
        : `<span class="badge badge-info item-thumb-badge">Popular</span>`;
      return `
        <article class="item-card" onclick="openProductDetail('${escapeHtml(item.id)}')">
          <div class="item-thumb">
            ${productArtwork(item)}
            <span class="item-cat-chip">${escapeHtml(item.category)}</span>
            ${promoTag}
          </div>
          <div class="item-card-body">
            <div class="item-eyebrow">${escapeHtml(sellerName)}</div>
            <div class="item-head">
              <div class="item-title">${escapeHtml(cleanTitle)}</div>
              <div class="item-price">${item.price.toFixed(2)}</div>
            </div>
            <p class="item-explain">Popular in ${escapeHtml(item.category)} (${item.popularity} interactions). Sign in to personalize.</p>
            <div class="fb-bar" onclick="event.stopPropagation()">
              <button class="btn btn-sm btn-primary" onclick="sendFeedback('${escapeHtml(item.id)}','purchase')">Buy</button>
              <button class="btn btn-sm btn-secondary" onclick="sendFeedback('${escapeHtml(item.id)}','like')">Like</button>
              <button class="btn btn-sm btn-outline" onclick="openProductDetail('${escapeHtml(item.id)}')">Details</button>
            </div>
          </div>
        </article>
      `;
    })
    .join("");
}

async function loadRecommendedShelf() {
  const uid = activeUserId();
  if (!uid) {
    renderGuestRecommendedShelf();
    return;
  }
  try {
    const data = await api(`/api/recommendations/${encodeURIComponent(uid)}`);
    renderChatResult(data, false);
  } catch {
    try {
      const data = await api("/api/chat", {
        method: "POST",
        body: JSON.stringify({ user_id: uid, message: "Recommend top options within my budget" }),
      });
      renderChatResult(data, false);
    } catch {
      renderGuestRecommendedShelf();
    }
  }
}

function renderArena(data) {
  const m = data.metrics || {};
  document.getElementById("arena-round-badge").textContent = `Round ${data.round}`;
  const kpis = [
    ["Reward / Turn", (m.reward_per_decision ?? 0).toFixed(3)],
    ["Click Rate", `${((m.click_rate ?? 0) * 100).toFixed(1)}%`],
    ["Purchase Rate", `${((m.purchase_rate ?? 0) * 100).toFixed(1)}%`],
    ["Satisfaction", `${((m.satisfaction ?? 0) * 100).toFixed(1)}%`],
    ["Retention", `${((m.retention ?? 0) * 100).toFixed(1)}%`],
    ["Seller Fairness", (m.merchant_jain ?? 1).toFixed(3)],
    ["Replans", m.replans ?? 0],
    ["Violations", m.hard_violations ?? 0],
  ];
  document.getElementById("arena-kpis").innerHTML = kpis
    .map(([l, v]) => `<div class="kpi"><div class="kpi-label">${l}</div><div class="kpi-value">${v}</div></div>`)
    .join("");

  renderTrajectoryChart(data.round_metrics || []);
  renderMerchantBars(m.merchant_exposures || {});

  const logs = (data.logs || []).slice().reverse();
  const eventsByRound = {};
  (data.events || []).forEach((e) => {
    eventsByRound[e.round] = eventsByRound[e.round] || [];
    eventsByRound[e.round].push(e);
  });

  document.getElementById("arena-log").innerHTML = logs.length
    ? logs
        .map((entry) => {
          const evts = (eventsByRound[entry.round] || [])
            .map((e) => `<span class="badge badge-warn">${escapeHtml(e.kind)}</span>`)
            .join(" ");
          return `
            <div class="log-entry ${entry.fairness_status !== "balanced" ? "warn" : ""}">
              <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:4px">
                <strong>Round ${entry.round}</strong>
                <div style="display:flex;gap:6px;flex-wrap:wrap">${evts} <span class="badge ${badgeClassForStatus(entry.fairness_status)}">${entry.fairness_status} - Fairness ${entry.merchant_jain.toFixed(2)}</span></div>
              </div>
              <div class="muted">${escapeHtml(entry.merchant_summary)}</div>
            </div>
          `;
        })
        .join("")
    : `<p class="muted">Arena reset. Step or run rounds to inspect multi-agent trajectories.</p>`;
}

function renderTrajectoryChart(points) {
  const box = document.getElementById("arena-line-chart");
  if (!points.length) {
    box.innerHTML = `<p class="muted">No simulation rounds yet.</p>`;
    return;
  }
  const w = 520, h = 225, padL = 42, padR = 16, padT = 30, padB = 28;
  const maxX = Math.max(1, points.length - 1);
  const pathFor = (key) =>
    points
      .map((p, i) => {
        const x = padL + (i / maxX) * (w - padL - padR);
        const y = h - padB - Math.max(0, Math.min(1, p[key])) * (h - padT - padB);
        return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  const midY = padT + (h - padT - padB) / 2;
  const lastRound = points[points.length - 1].round;
  box.innerHTML = `
    <svg viewBox="0 0 ${w} ${h}" width="100%" height="225">
      <line x1="${padL}" y1="${padT}" x2="${w - padR}" y2="${padT}" stroke="var(--chart-grid)" />
      <line x1="${padL}" y1="${midY}" x2="${w - padR}" y2="${midY}" stroke="var(--chart-grid)" />
      <line x1="${padL}" y1="${h - padB}" x2="${w - padR}" y2="${h - padB}" stroke="var(--chart-axis)" />
      <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${h - padB}" stroke="var(--chart-axis)" />
      <text x="${padL - 6}" y="${padT + 4}" text-anchor="end" fill="var(--muted)" font-size="10">100%</text>
      <text x="${padL - 6}" y="${midY + 4}" text-anchor="end" fill="var(--muted)" font-size="10">50%</text>
      <text x="${padL - 6}" y="${h - padB + 3}" text-anchor="end" fill="var(--muted)" font-size="10">0%</text>
      <text x="${padL}" y="${h - 8}" fill="var(--muted)" font-size="10">Round 0</text>
      <text x="${w - padR}" y="${h - 8}" text-anchor="end" fill="var(--muted)" font-size="10">Round ${lastRound}</text>
      <path d="${pathFor("satisfaction")}" fill="none" stroke="var(--accent)" stroke-width="2.6" stroke-linecap="round" />
      <path d="${pathFor("retention")}" fill="none" stroke="var(--emerald)" stroke-width="2.2" stroke-dasharray="5 3" stroke-linecap="round" />
      <path d="${pathFor("merchant_jain")}" fill="none" stroke="var(--accent-cyan)" stroke-width="2.2" stroke-linecap="round" />
      <text x="${padL}" y="16" fill="var(--accent)" font-size="11" font-weight="700">Satisfaction</text>
      <text x="${padL + 105}" y="16" fill="var(--emerald)" font-size="11" font-weight="700">Retention (dashed)</text>
      <text x="${padL + 202}" y="16" fill="var(--accent-cyan)" font-size="11" font-weight="700">Seller Fairness</text>
    </svg>
  `;
}

function renderMerchantBars(exposures) {
  const box = document.getElementById("arena-merchant-chart");
  const entries = Object.entries(exposures);
  if (!entries.length) {
    box.innerHTML = `<p class="muted">No merchant exposure data yet.</p>`;
    return;
  }
  const maxVal = Math.max(1, ...entries.map(([, v]) => v));
  const w = 520, h = 215, pad = 34;
  const barW = (w - pad * 2) / entries.length;
  const bars = entries
    .map(([mid, val], idx) => {
      const barH = (val / maxVal) * (h - pad * 2);
      const x = pad + idx * barW + 10;
      const y = h - pad - barH;
      const bw = Math.max(18, barW - 20);
      const label = merchantName(mid).split(/\s+/)[0];
      return `
        <rect x="${x}" y="${y}" width="${bw}" height="${barH}" rx="8" fill="url(#sellerBarGrad)" />
        <text x="${x + bw / 2}" y="${y - 6}" text-anchor="middle" fill="var(--text)" font-size="11" font-weight="700">${val}</text>
        <text x="${x + bw / 2}" y="${h - 12}" text-anchor="middle" fill="var(--muted)" font-size="11" font-weight="500">${escapeHtml(label)}</text>
      `;
    })
    .join("");
  box.innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="215"><defs><linearGradient id="sellerBarGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="var(--accent)"/><stop offset="100%" stop-color="var(--accent-2)"/></linearGradient></defs>${bars}</svg>`;
}

function renderEvaluationPanel() {
  const ev = appState.evaluation;
  const chartBox = document.getElementById("eval-chart");
  const tableWrap = document.getElementById("eval-table-wrap");
  if (!ev || !ev.aggregate) {
    chartBox.innerHTML = `<p class="muted">No evaluation loaded yet.</p>`;
    tableWrap.innerHTML = "";
    return;
  }
  const variants = Object.keys(ev.aggregate);
  const maxR = Math.max(0.85, ...variants.map((v) => ev.aggregate[v].reward_per_decision.mean));
  const w = 740, h = 220, pad = 36;
  const bw = (w - pad * 2) / variants.length;
  chartBox.innerHTML = `
    <svg viewBox="0 0 ${w} ${h}" width="100%" height="220">
      <defs>
        <linearGradient id="evalWinGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="var(--accent)" />
          <stop offset="100%" stop-color="var(--accent)" />
        </linearGradient>
      </defs>
      ${variants
        .map((v, i) => {
          const val = ev.aggregate[v].reward_per_decision.mean;
          const bh = (val / maxR) * (h - pad * 2);
          const x = pad + i * bw + 14;
          const barW = bw - 28;
          const y = h - pad - bh;
          const fill = v === "learned" ? "url(#evalWinGrad)" : "var(--chart-bar-alt)";
          return `
            <rect x="${x}" y="${y}" width="${barW}" height="${bh}" rx="8" fill="${fill}" opacity="${v === "learned" ? "1" : "0.78"}" />
            <text x="${x + barW / 2}" y="${y - 7}" text-anchor="middle" fill="var(--text)" font-size="11" font-weight="700">${val.toFixed(4)}</text>
            <text x="${x + barW / 2}" y="${h - 12}" text-anchor="middle" fill="var(--text-secondary)" font-size="11" font-weight="${v === "learned" ? "700" : "500"}">${v}</text>
          `;
        })
        .join("")}
    </svg>
  `;
  const cols = ["reward_per_decision", "click_rate", "purchase_rate", "satisfaction", "retention", "slate_diversity", "merchant_jain", "item_hhi", "replans", "hard_violations"];
  const colLabels = {
    reward_per_decision: "reward / turn",
    merchant_jain: "seller fairness",
    item_hhi: "item concentration",
  };
  tableWrap.innerHTML = `
    <table>
      <thead><tr><th>Policy</th>${cols.map((c) => `<th>${escapeHtml(colLabels[c] || c.replace(/_/g, " "))}</th>`).join("")}</tr></thead>
      <tbody>
        ${variants
          .map(
            (v) =>
              `<tr class="${v === "learned" ? "highlight-row" : ""}"><td><strong>${escapeHtml(v)}</strong></td>${cols
                .map((c) => `<td>${ev.aggregate[v][c].mean.toFixed(c === "replans" || c === "hard_violations" ? 1 : 4)}</td>`)
                .join("")}</tr>`
          )
          .join("")}
      </tbody>
    </table>
  `;
}

function renderCatalogFilters() {
  document.getElementById("cat-filter-category").innerHTML =
    `<option value="">All Categories</option>` + appState.categories.map((c) => `<option value="${c}">${c}</option>`).join("");
  document.getElementById("cat-filter-merchant").innerHTML =
    `<option value="">All Sellers</option>` +
    Object.keys(appState.merchants)
      .map((m) => `<option value="${m}">${escapeHtml(merchantName(m))}</option>`)
      .join("");
}

function renderCatalogTable() {
  const cat = document.getElementById("cat-filter-category").value;
  const merch = document.getElementById("cat-filter-merchant").value;
  const rows = appState.items.filter((i) => (!cat || i.category === cat) && (!merch || i.merchant === merch));
  document.getElementById("catalog-table-wrap").innerHTML = `
    <table>
      <thead>
        <tr>
          <th>ID</th><th>Product</th><th>Category</th><th>Merchant</th>
          <th>Price</th><th>Stock</th><th>Delivery</th><th>Pop</th><th>Desc</th><th>Rel / Claim</th>
        </tr>
      </thead>
      <tbody>
        ${rows
          .map(
            (i) => `
            <tr class="clickable-row" onclick="openProductDetail('${escapeHtml(i.id)}')">
              <td><code>${escapeHtml(i.id)}</code></td>
              <td>${escapeHtml(cleanProductTitle(i.name))} ${i.promo_label ? `<span class="badge badge-warn">${escapeHtml(i.promo_label)}</span>` : ""}</td>
              <td>${escapeHtml(i.category)}</td>
              <td>${escapeHtml(merchantName(i.merchant))}</td>
              <td>${i.price.toFixed(2)}</td>
              <td>${i.stock}</td>
              <td>${escapeHtml(formatDeliveryCoverage(i.regions))}</td>
              <td>${i.popularity}</td>
              <td>v${i.description_version}</td>
              <td>${i.merchant_reliability.toFixed(2)} / ${i.claimed_quality.toFixed(2)}</td>
            </tr>
          `
          )
          .join("")}
      </tbody>
    </table>
  `;
}

function renderFairnessAudit() {
  const audit = appState.fairness_audit;
  const badge = document.getElementById("audit-badge");
  badge.textContent = audit.status;
  badge.className = `badge ${badgeClassForStatus(audit.status)}`;

  const userRows = Object.entries(audit.user_coverage)
    .map(
      ([uid, info]) =>
        `<tr><td>${escapeHtml(shopperName(uid))}</td><td>${info.budget}</td><td>${escapeHtml(info.region)}</td><td>${info.feasible_items}</td><td>${info.satisfaction}</td></tr>`
    )
    .join("");

  document.getElementById("fairness-audit-panel").innerHTML = `
    <dl class="kv-list">
      <dt>Seller Fairness</dt><dd>${audit.merchant_jain.toFixed(4)}</dd>
      <dt>Category Entropy</dt><dd>${audit.category_entropy.toFixed(4)}</dd>
      <dt>Findings</dt><dd>${audit.findings.map(escapeHtml).join(" ")}</dd>
    </dl>
    <div class="table-wrap">
      <table>
        <thead><tr><th>User</th><th>Budget</th><th>State</th><th>Feasible</th><th>Satisfaction</th></tr></thead>
        <tbody>${userRows}</tbody>
      </table>
    </div>
  `;
}

async function loadTeam() {
  let members = [];
  try {
    const res = await api("/api/team");
    members = res.members || [];
  } catch {
    members = [];
  }
  document.getElementById("team-count-badge").textContent = `${members.length} Members`;
  document.getElementById("team-grid").innerHTML = members
    .map((m) => {
      const initials = m.name
        .split(/\s+/)
        .filter(Boolean)
        .slice(0, 2)
        .map((w) => w[0].toUpperCase())
        .join("");
      return `
        <article class="team-card">
          <div class="team-head">
            <div class="avatar">${escapeHtml(initials)}</div>
            <div class="team-name">${escapeHtml(m.name)}</div>
          </div>
          <p class="muted">${escapeHtml(m.responsibility)}</p>
          <div class="team-files">
            ${m.files.map((f) => `<code>${escapeHtml(f)}</code>`).join("")}
          </div>
        </article>
      `;
    })
    .join("");
  syncAllCustomSelects();
}

async function loadInitialState() {
  appState = await api("/api/state");
  renderTopStatus();
  renderUserControls();
  renderStoreCategoryPills();
  renderStoreCatalogGrid();
  renderCatalogFilters();
  renderCatalogTable();
  renderEvaluationPanel();
  renderFairnessAudit();
  document.getElementById("lab-status").textContent =
    `${appState.policy_info.states_learned} Q-states - 12 held-out seeds x 24 rounds`;
  loadTeam();
  loadRecommendedShelf();
}

function switchAuthMode(mode) {
  const isLogin = mode === "login";
  document.getElementById("auth-tab-login").classList.toggle("active", isLogin);
  document.getElementById("auth-tab-register").classList.toggle("active", !isLogin);
  document.getElementById("auth-login-form").hidden = !isLogin;
  document.getElementById("auth-register-form").hidden = isLogin;
  document.getElementById("auth-modal-title").textContent = isLogin ? "Sign In" : "Create Account";
  const errBox = document.getElementById("auth-error-box");
  if (errBox) errBox.hidden = true;
  syncAllCustomSelects();
}

function openAuthModal(mode = "login", reason = "") {
  const modal = document.getElementById("auth-modal");
  if (!modal) return;
  modal.hidden = false;
  switchAuthMode(mode);
  const reasonBox = document.getElementById("auth-reason-box");
  if (reasonBox) {
    reasonBox.textContent = reason;
    reasonBox.hidden = !reason;
  }
  const targetInput = document.getElementById(mode === "login" ? "login-username" : "reg-name");
  if (targetInput) setTimeout(() => targetInput.focus(), 20);
}
window.openAuthModal = openAuthModal;

function closeAuthModal() {
  const modal = document.getElementById("auth-modal");
  if (modal) modal.hidden = true;
}

function showAuthError(msg) {
  const errBox = document.getElementById("auth-error-box");
  if (!errBox) return;
  errBox.textContent = msg;
  errBox.hidden = false;
}

function refreshAfterAuthChange() {
  renderTopStatus();
  renderUserControls();
  renderStoreCatalogGrid();
  renderCatalogTable();
  renderFairnessAudit();
  if (currentDetailItemId) openProductDetail(currentDetailItemId);
  else loadRecommendedShelf();
}

async function performLogin(username, password) {
  try {
    const res = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    appState = res.state;
    closeAuthModal();
    refreshAfterAuthChange();
  } catch (err) {
    const msg =
      err.status === 404
        ? "Authentication service is not running on this server yet. Please restart python app.py."
        : err.message;
    showAuthError(msg);
  }
}

async function performRegister(payload) {
  try {
    const res = await api("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    appState = res.state;
    closeAuthModal();
    refreshAfterAuthChange();
  } catch (err) {
    const msg =
      err.status === 404
        ? "Authentication service is not running on this server yet. Please restart python app.py."
        : err.message;
    showAuthError(msg);
  }
}

async function logoutSession() {
  try {
    const res = await api("/api/auth/logout", { method: "POST" });
    appState = res.state;
  } catch {
    if (appState) appState.auth = { authenticated: false, user: null, demo_accounts: appState.auth?.demo_accounts || [] };
  }
  refreshAfterAuthChange();
}

function setStoreSidebarOpen(isOpen) {
  const workspace = document.getElementById("store-workspace");
  const reopenBar = document.getElementById("sidebar-reopen-bar");
  const sidebar = document.getElementById("store-sidebar");
  if (!workspace || !reopenBar || !sidebar) return;
  workspace.classList.toggle("sidebar-collapsed", !isOpen);
  reopenBar.hidden = isOpen;
  sidebar.setAttribute("aria-hidden", String(!isOpen));
}

function bindEvents() {
  document.getElementById("btn-topbar-signin").addEventListener("click", () => openAuthModal("login"));
  document.getElementById("btn-topbar-signup").addEventListener("click", () => openAuthModal("register"));
  document.getElementById("btn-topbar-signout").addEventListener("click", logoutSession);
  document.getElementById("btn-sidebar-signin").addEventListener("click", () => openAuthModal("login"));
  document.getElementById("btn-sidebar-signup").addEventListener("click", () => openAuthModal("register"));
  document.getElementById("btn-profile-signin").addEventListener("click", () => openAuthModal("login"));
  document.getElementById("btn-profile-signup").addEventListener("click", () => openAuthModal("register"));
  document.getElementById("btn-close-auth-modal").addEventListener("click", closeAuthModal);
  document.getElementById("auth-modal-backdrop").addEventListener("click", closeAuthModal);
  document.getElementById("auth-tab-login").addEventListener("click", () => switchAuthMode("login"));
  document.getElementById("auth-tab-register").addEventListener("click", () => switchAuthMode("register"));

  document.addEventListener("keydown", (e) => {
    const modal = document.getElementById("auth-modal");
    if (e.key === "Escape" && modal && !modal.hidden) closeAuthModal();
  });

  document.getElementById("auth-login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const username = document.getElementById("login-username").value.trim();
    const password = document.getElementById("login-password").value;
    await performLogin(username, password);
  });

  document.getElementById("auth-register-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const chosenState = document.getElementById("reg-region").value;
    if (!chosenState) {
      showAuthError("Please select your state for delivery.");
      return;
    }
    await performRegister({
      name: document.getElementById("reg-name").value.trim(),
      username: document.getElementById("reg-username").value.trim(),
      password: document.getElementById("reg-password").value,
      budget: Number(document.getElementById("reg-budget").value),
      region: chosenState,
      declared_category: document.getElementById("reg-category").value,
    });
  });

  const pwForm = document.getElementById("password-form");
  document.getElementById("btn-toggle-password").addEventListener("click", () => {
    pwForm.hidden = !pwForm.hidden;
    document.getElementById("pw-message").hidden = true;
  });
  document.getElementById("btn-cancel-password").addEventListener("click", () => {
    pwForm.reset();
    pwForm.hidden = true;
  });

  document.getElementById("password-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const msg = document.getElementById("pw-message");
    const showMsg = (text, ok) => {
      msg.textContent = text;
      msg.className = ok ? "detail-toast" : "auth-error";
      msg.hidden = false;
    };
    const current = document.getElementById("pw-current").value;
    const next = document.getElementById("pw-new").value;
    if (next !== document.getElementById("pw-confirm").value) {
      showMsg("The new passwords do not match.", false);
      return;
    }
    try {
      await api("/api/auth/password", {
        method: "POST",
        body: JSON.stringify({ current_password: current, new_password: next }),
      });
      e.target.reset();
      showMsg("Password updated.", true);
    } catch (err) {
      showMsg(err.message, false);
    }
  });

  document.getElementById("store-search-input").addEventListener("input", renderStoreCatalogGrid);
  document.getElementById("store-sort").addEventListener("change", renderStoreCatalogGrid);
  document.getElementById("btn-back-to-store").addEventListener("click", closeProductDetail);
  const closeSidebarBtn = document.getElementById("btn-close-sidebar");
  const openSidebarBtn = document.getElementById("btn-open-sidebar");
  if (closeSidebarBtn) closeSidebarBtn.addEventListener("click", () => setStoreSidebarOpen(false));
  if (openSidebarBtn) openSidebarBtn.addEventListener("click", () => setStoreSidebarOpen(true));
  document.getElementById("cat-filter-category").addEventListener("change", renderCatalogTable);
  document.getElementById("cat-filter-merchant").addEventListener("change", renderCatalogTable);

  document.querySelectorAll(".chip-btn:not(.demo-login-chip)").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("chat-input").value = btn.dataset.prompt;
      document.getElementById("chat-form").requestSubmit();
    });
  });

  document.getElementById("btn-reset-session").addEventListener("click", async () => {
    appState = await api("/api/reset", { method: "POST" });
    closeProductDetail();
    renderTopStatus();
    renderUserControls();
    renderStoreCategoryPills();
    renderStoreCatalogGrid();
    renderCatalogTable();
    renderFairnessAudit();
    loadRecommendedShelf();
    const traceBadge = document.getElementById("trace-status-badge");
    traceBadge.textContent = "Waiting for query";
    traceBadge.className = "badge badge-neutral";
    const inspector = document.getElementById("inspector-content");
    inspector.className = "inspector-empty";
    inspector.innerHTML = `<p class="muted">Run a search or browse in the <strong>Store</strong> tab to view the underlying reasoning trace here.</p>`;
  });

  document.getElementById("btn-apply-user").addEventListener("click", async () => {
    const uid = activeUserId();
    if (!uid) {
      openAuthModal("login", "Sign in to update your budget and category filters.");
      return;
    }
    const allowed = Array.from(document.querySelectorAll(".allow-cat-cb:checked")).map((c) => c.value);
    appState = await api(`/api/user/${encodeURIComponent(uid)}`, {
      method: "PATCH",
      body: JSON.stringify({
        budget: Number(document.getElementById("ctrl-budget").value),
        region: document.getElementById("ctrl-region").value,
        declared_category: document.getElementById("ctrl-declared").value,
        allowed_categories: allowed,
      }),
    });
    renderTopStatus();
    renderUserControls();
    renderStoreCatalogGrid();
    renderFairnessAudit();
    if (currentDetailItemId) openProductDetail(currentDetailItemId);
    else loadRecommendedShelf();
  });

  document.getElementById("chat-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const uid = activeUserId();
    if (!uid) {
      openAuthModal("login", "Sign in or create an account so the AI can tailor recommendations for you.");
      return;
    }
    const msg = document.getElementById("chat-input").value.trim();
    if (!msg) return;
    const totalBudgetRaw = document.getElementById("ctrl-total-budget").value;
    const strategyOverride = document.getElementById("ctrl-strategy").value || null;
    try {
      const res = await api("/api/chat", {
        method: "POST",
        body: JSON.stringify({
          user_id: uid,
          message: msg,
          total_budget: totalBudgetRaw ? Number(totalBudgetRaw) : null,
          strategy_override: strategyOverride,
        }),
      });
      appState = await api("/api/state");
      renderTopStatus();
      syncAuthUI();
      renderStoreCatalogGrid();
      renderChatResult(res, true);
      renderFairnessAudit();
    } catch (err) {
      alert(err.message);
    }
  });

  const arenaPayload = () => ({
    seed: Number(document.getElementById("arena-seed").value),
    rounds: Number(document.getElementById("arena-rounds").value),
    approach: document.getElementById("arena-approach").value,
    planning: document.getElementById("arena-planning").checked,
    uncertainty: document.getElementById("arena-uncertainty").checked,
    dynamic: document.getElementById("arena-dynamic").checked,
  });

  document.getElementById("btn-arena-reset").addEventListener("click", async () => {
    renderArena(await api("/api/arena/init", { method: "POST", body: JSON.stringify(arenaPayload()) }));
  });
  document.getElementById("btn-arena-step").addEventListener("click", async () => {
    renderArena(await api("/api/arena/step", { method: "POST" }));
  });
  document.getElementById("btn-arena-run").addEventListener("click", async () => {
    const btn = document.getElementById("btn-arena-run");
    btn.disabled = true;
    try {
      renderArena(await api("/api/arena/run", { method: "POST", body: JSON.stringify(arenaPayload()) }));
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById("btn-train-policy").addEventListener("click", async () => {
    const btn = document.getElementById("btn-train-policy");
    const status = document.getElementById("lab-status");
    btn.disabled = true;
    status.textContent = "Training Q-policy (200 episodes)...";
    try {
      const res = await api("/api/train", { method: "POST", body: JSON.stringify({ episodes: 200, rounds: 24, seed: 7 }) });
      appState = await api("/api/state");
      renderTopStatus();
      status.textContent = `Trained ${res.states_learned} Q-states (${res.training_decisions} updates).`;
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById("btn-run-eval").addEventListener("click", async () => {
    const btn = document.getElementById("btn-run-eval");
    const status = document.getElementById("lab-status");
    btn.disabled = true;
    status.textContent = "Running 12-seed evaluation...";
    try {
      const res = await api("/api/evaluate", { method: "POST", body: JSON.stringify({ seeds: 12, seed_start: 100, rounds: 24 }) });
      appState.evaluation = res;
      renderEvaluationPanel();
      status.textContent = `${appState.policy_info.states_learned} Q-states - evaluation updated.`;
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById("llm-config-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await api("/api/llm/config", {
      method: "POST",
      body: JSON.stringify({
        mode: document.getElementById("llm-mode").value,
        gemini_api_key: document.getElementById("llm-gemini-key").value,
        gemini_model: document.getElementById("llm-gemini-model").value,
        openai_api_key: document.getElementById("llm-openai-key").value,
        openai_base_url: document.getElementById("llm-openai-url").value,
        openai_model: document.getElementById("llm-openai-model").value,
        ollama_host: document.getElementById("llm-ollama-host").value,
        ollama_model: document.getElementById("llm-ollama-model").value,
      }),
    });
    appState.llm_status = res.llm_status;
    renderTopStatus();
    document.getElementById("llm-test-result").textContent = `Saved (${res.llm_status.active_provider}).`;
  });

  document.getElementById("btn-test-llm").addEventListener("click", async () => {
    const out = document.getElementById("llm-test-result");
    out.textContent = "Testing...";
    const res = await api("/api/llm/test", { method: "POST" });
    out.textContent = `[${res.provider}] ${res.message}`;
  });
}

setupTabs();
enhanceSelects();
bindEvents();
loadInitialState();
