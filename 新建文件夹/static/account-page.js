const accountParams = new URLSearchParams(window.location.search);
const adminKey = accountParams.get("admin_key") || "";
const accountUserId = accountParams.get("user_id") || "1";

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

function money(value) {
  const number = Number(value || 0);
  return `¥${number.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function dateText(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return esc(value);
  return date.toLocaleString("zh-CN", { hour12: false });
}

function datasetText(value) {
  return value === "weekly" ? "股价行情" : "财务数据";
}

function statusText(value) {
  if (value === "unlocked") return "已解锁";
  if (value === "downloaded" || value === "completed") return "已下载";
  return value || "—";
}

function renderTasks(tasks) {
  const tbody = document.getElementById("accountTaskRows");
  const count = document.getElementById("taskCount");
  count.textContent = `共 ${tasks.length} 条`;
  if (!tasks.length) {
    tbody.innerHTML = '<tr><td colspan="9" class="empty">暂无下载任务</td></tr>';
    return;
  }
  tbody.innerHTML = tasks.map((task) => `
    <tr>
      <td>${esc(dateText(task.created_at))}</td>
      <td>${esc(datasetText(task.dataset))}</td>
      <td>${esc(task.index_label || "—")}</td>
      <td>${esc(task.company || "—")}</td>
      <td>${task.year_from && task.year_to ? `${task.year_from}–${task.year_to}` : "—"}</td>
      <td>${esc(task.metrics || "—")}</td>
      <td>${Number(task.row_count || 0).toLocaleString("zh-CN")} 行</td>
      <td><span class="task-status ${task.status === "unlocked" ? "unlocked" : ""}">${esc(statusText(task.status))}</span></td>
      <td>
        <span class="task-progress"><i style="width:${Number(task.progress || 0)}%"></i></span>
        <small class="task-progress-text">${Number(task.progress || 0)}%</small>
      </td>
    </tr>
  `).join("");
}

function renderUsers(users) {
  const tbody = document.getElementById("adminUserRows");
  tbody.innerHTML = users.map((user) => `
    <tr data-user-id="${user.id}">
      <td>${esc(user.name)}</td>
      <td>${esc(user.email || "—")}</td>
      <td>
        <select class="role-select">
          <option value="user" ${user.role === "user" ? "selected" : ""}>用户</option>
          <option value="admin" ${user.role === "admin" ? "selected" : ""}>管理员</option>
        </select>
      </td>
      <td><input class="balance-input" type="number" min="0" step="0.01" value="${Number(user.balance || 0).toFixed(2)}"></td>
      <td><button class="admin-save" type="button">保存</button></td>
    </tr>
  `).join("");
}

async function loadAccount() {
  try {
    const url = `/api/account?user_id=${encodeURIComponent(accountUserId)}&admin_key=${encodeURIComponent(adminKey)}`;
    const res = await fetch(url, { cache: "no-store" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "加载失败");

    document.getElementById("accountName").textContent = data.user.name;
    document.getElementById("accountEmail").textContent = data.user.email || "—";
    document.getElementById("accountBalance").textContent = money(data.user.balance);
    document.getElementById("accountDownloadRows").textContent = `${Number(data.download_rows || 0).toLocaleString("zh-CN")} 行`;
    document.getElementById("accountDownloadCount").textContent = `${Number(data.download_count || 0)} 次`;
    renderTasks(data.tasks || []);

    if (data.is_admin) {
      document.getElementById("adminPanel").classList.remove("hidden");
      renderUsers(data.users || []);
    }
  } catch (error) {
    document.getElementById("accountTaskRows").innerHTML =
      `<tr><td colspan="8" class="empty">加载失败：${esc(error.message)}</td></tr>`;
  }
}

document.getElementById("adminUserRows").addEventListener("click", async (event) => {
  const button = event.target.closest(".admin-save");
  if (!button) return;
  const row = button.closest("tr");
  const userId = Number(row.dataset.userId);
  const role = row.querySelector(".role-select").value;
  const balance = Number(row.querySelector(".balance-input").value);
  button.disabled = true;
  try {
    const res = await fetch("/api/admin/users", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ admin_key: adminKey, user_id: userId, role, balance }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "保存失败");
    if (userId === Number(accountUserId)) {
      document.getElementById("accountBalance").textContent = money(data.user.balance);
    }
    if (typeof showToast === "function") showToast(`已更新 ${data.user.name}：${role === "admin" ? "管理员" : "用户"} · ${money(data.user.balance)}`);
  } catch (error) {
    if (typeof showToast === "function") showToast(`保存失败：${error.message}`);
  } finally {
    button.disabled = false;
  }
});

loadAccount();
