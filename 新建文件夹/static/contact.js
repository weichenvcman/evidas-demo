const form = document.getElementById("contactForm");
const success = document.getElementById("contactSuccess");
const hint = document.getElementById("contactHint");
const submit = document.getElementById("contactSubmit");
const again = document.getElementById("contactAgain");

function setHint(text, isError = false) {
  hint.textContent = text;
  hint.classList.toggle("error", isError);
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const name = document.getElementById("contactName").value.trim();
  const email = document.getElementById("contactEmail").value.trim();
  const message = document.getElementById("contactMessage").value.trim();

  if (!message) {
    setHint("请填写需求描述。", true);
    document.getElementById("contactMessage").focus();
    return;
  }
  if (message.length > 5000) {
    setHint("需求描述最多 5000 字。", true);
    return;
  }
  if (email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    setHint("邮箱格式不正确，请检查。", true);
    document.getElementById("contactEmail").focus();
    return;
  }

  submit.disabled = true;
  setHint("正在提交…");

  try {
    const res = await fetch("/api/contact", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, email, message }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || "提交失败，请稍后再试");

    form.classList.add("hidden");
    success.classList.remove("hidden");
    setHint("");
  } catch (err) {
    setHint(err.message || "提交失败，请稍后再试。", true);
  } finally {
    submit.disabled = false;
  }
});

again.addEventListener("click", () => {
  form.reset();
  form.classList.remove("hidden");
  success.classList.add("hidden");
  setHint("提交后会保存到后台数据库");
  document.getElementById("contactName").focus();
});
