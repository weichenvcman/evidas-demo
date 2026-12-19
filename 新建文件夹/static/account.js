const accountBtn = document.getElementById("accountBtn");
const accountMenu = document.getElementById("accountMenu");
const currentUserId = (() => {
  const value = Number(new URLSearchParams(window.location.search).get("user_id"));
  return Number.isInteger(value) && value > 0 ? value : 1;
})();
let currentAccountName = "当前账号";

document.querySelectorAll('a[href="/account"]').forEach((link) => {
  link.href = `/account?user_id=${encodeURIComponent(currentUserId)}`;
});
document.querySelectorAll('a[href="/"]').forEach((link) => {
  link.href = `/?user_id=${encodeURIComponent(currentUserId)}`;
});

fetch(`/api/account?user_id=${encodeURIComponent(currentUserId)}`, { cache: "no-store" })
  .then((res) => (res.ok ? res.json() : null))
  .then((data) => {
    if (!data || !data.user) return;
    currentAccountName = data.user.name || currentAccountName;
    document.querySelectorAll(".account-name").forEach((el) => {
      el.textContent = currentAccountName;
    });
    document.querySelectorAll(".avatar").forEach((el) => {
      el.textContent = currentAccountName.slice(0, 1);
    });
  })
  .catch(() => {});

function showToast(message) {
  let toast = document.getElementById("toast");
  if (!toast) {
    toast = document.createElement("div");
    toast.id = "toast";
    toast.className = "toast hidden";
    toast.setAttribute("role", "status");
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => toast.classList.add("hidden"), 2800);
}

if (accountBtn && accountMenu) {
  accountBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    const hidden = accountMenu.classList.toggle("hidden");
    accountBtn.setAttribute("aria-expanded", String(!hidden));
  });

  document.addEventListener("click", (event) => {
    if (!accountMenu.contains(event.target) && !accountBtn.contains(event.target)) {
      accountMenu.classList.add("hidden");
      accountBtn.setAttribute("aria-expanded", "false");
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      accountMenu.classList.add("hidden");
      accountBtn.setAttribute("aria-expanded", "false");
    }
  });
}

document.querySelectorAll("[data-logout]").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (accountMenu) {
      accountMenu.classList.add("hidden");
      if (accountBtn) accountBtn.setAttribute("aria-expanded", "false");
    }
    showToast(`Demo 模式：暂未接入真实登录，当前账号为 ${currentAccountName}`);
  });
});
